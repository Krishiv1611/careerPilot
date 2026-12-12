
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field
from datetime import datetime, timedelta, timezone
import hashlib
import logging
import secrets

from models.database import get_db
from models.user_model import User
from models.user_prefs_model import UserPrefs
from services.reminder_service import get_preferences
from utils.auth import (
    COOKIE_NAME,
    clear_session_cookie,
    get_current_user,
    get_password_hash,
    session_needs_refresh,
    set_session_cookie,
    user_from_session,
    verify_password,
)
from services.auth_security_service import LoginThrottle, validate_password

from config import get_settings
from services import account_service, email_service, usage
from models.auth_token_model import AuthToken

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = logging.getLogger(__name__)
login_throttle = LoginThrottle(
    max_attempts=get_settings().auth_login_max_attempts,
    window_seconds=get_settings().auth_login_window_seconds,
)

# --- Schemas ---
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    full_name: str | None = None

class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: str | None = None
    timezone: str = "Asia/Kolkata"
    onboarded_at: datetime | None = None
    onboarding_step: int = 0

    class Config:
        from_attributes = True


class OnboardingProgress(BaseModel):
    step: int = Field(ge=0, le=4)


def _user_response(db: Session, user: User) -> UserResponse:
    step = db.scalar(select(UserPrefs.onboarding_step).where(UserPrefs.user_id == user.id)) or 0
    return UserResponse.model_validate(user).model_copy(update={"onboarding_step": step})

# --- Endpoints ---

@router.post("/signup", response_model=UserResponse)
def signup(user: UserCreate, db: Session = Depends(get_db)):
    email = user.email.strip().lower()
    db_user = db.query(User).filter(func.lower(User.email) == email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    try:
        password = validate_password(user.password)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    hashed_password = get_password_hash(password)
    new_user = User(email=email, hashed_password=hashed_password, full_name=user.full_name)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@router.post("/login")
def login(
    response: Response,
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    # OAuth2PasswordRequestForm expects 'username' and 'password'
    # We use 'email' as the username
    client_host = request.client.host if request.client else "unknown"
    throttle_key = f"{client_host}:{form_data.username.casefold()}"
    if not login_throttle.is_allowed(throttle_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Try again in a few minutes.",
        )

    user = db.query(User).filter(func.lower(User.email) == form_data.username.strip().lower()).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        login_throttle.record_failure(throttle_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    login_throttle.reset(throttle_key)
    
    set_session_cookie(response, user)
    return {"authenticated": True}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    """End this session and revoke every other session for the account."""
    user, _ = user_from_session(db, request.cookies.get(COOKIE_NAME))
    if user is not None:
        user.token_version = (user.token_version or 0) + 1
        db.commit()
    clear_session_cookie(response)
    return {"authenticated": False}

@router.get("/me", response_model=UserResponse)
def read_users_me(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if session_needs_refresh(request):
        set_session_cookie(response, current_user)
    return _user_response(db, current_user)


@router.put("/me/onboarding", response_model=UserResponse)
def save_onboarding_progress(
    progress: OnboardingProgress,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_preferences(db, current_user.id).onboarding_step = progress.step
    db.commit()
    return _user_response(db, current_user)


@router.post("/me/onboarded", response_model=UserResponse)
def mark_onboarded(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.onboarded_at is None:
        current_user.onboarded_at = datetime.now(timezone.utc)
        db.commit()
    return _user_response(db, current_user)


@router.get("/me/usage")
def read_my_usage(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return usage.usage_summary(db, current_user.id)


# --- Password reset and email verification ---

RESET_TTL = timedelta(minutes=30)
VERIFY_TTL = timedelta(hours=24)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=10, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _issue_token(db: Session, user: User, purpose: str, ttl: timedelta) -> str:
    token = secrets.token_urlsafe(32)
    db.add(AuthToken(
        user_id=user.id,
        purpose=purpose,
        token_hash=_hash_token(token),
        expires_at=datetime.now(timezone.utc) + ttl,
    ))
    db.commit()
    return token


def _consume_token(db: Session, token: str, purpose: str) -> int:
    now = datetime.now(timezone.utc)
    user_id = db.scalar(update(AuthToken).where(
        AuthToken.token_hash == _hash_token(token),
        AuthToken.purpose == purpose,
        AuthToken.used_at.is_(None),
        AuthToken.expires_at > now,
    ).values(used_at=now).returning(AuthToken.user_id))
    if user_id is None:
        raise HTTPException(status_code=400, detail="This link is invalid or has expired. Request a new one.")
    return user_id


def _send_password_reset(bind, email: str) -> None:
    with Session(bind=bind) as db:
        user = db.query(User).filter(func.lower(User.email) == email).first()
        if user is None:
            return
        recipient = user.email
        token = _issue_token(db, user, "reset", RESET_TTL)
    link = f"{get_settings().frontend_url}/reset-password?token={token}"
    try:
        email_service.send(
            recipient,
            "Reset your CareerPilot password",
            "Someone asked to reset the password for this CareerPilot account.\n\n"
            f"Reset it here (valid for 30 minutes): {link}\n\n"
            "If this wasn't you, ignore this email. Your password stays the same.",
        )
    except (email_service.EmailSendFailed, email_service.EmailNotConfigured) as error:
        logger.warning("Password reset email could not be delivered (%s)", type(error).__name__)


@router.post("/password/forgot", status_code=202)
def forgot_password(request: ForgotPasswordRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    background_tasks.add_task(_send_password_reset, db.get_bind(), request.email.strip().lower())
    return {"status": "accepted"}


@router.post("/password/reset", status_code=204)
def reset_password(request: ResetPasswordRequest, db: Session = Depends(get_db)):
    try:
        password = validate_password(request.new_password)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    user_id = _consume_token(db, request.token, "reset")
    db.execute(update(User).where(User.id == user_id).values(
        hashed_password=get_password_hash(password),
        token_version=User.token_version + 1,
    ))
    db.commit()
    return Response(status_code=204)


@router.post("/verify/send", status_code=202)
def send_verification(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.email_verified_at is None:
        token = _issue_token(db, current_user, "verify", VERIFY_TTL)
        link = f"{get_settings().frontend_url}/verify-email?token={token}"
        email_service.send(
            current_user.email,
            "Confirm your CareerPilot email",
            f"Confirm this address for CareerPilot (valid for 24 hours): {link}",
        )
    return {"status": "accepted"}


@router.post("/verify", status_code=204)
def verify_email(request: VerifyEmailRequest, db: Session = Depends(get_db)):
    user_id = _consume_token(db, request.token, "verify")
    db.execute(update(User).where(User.id == user_id, User.email_verified_at.is_(None)).values(
        email_verified_at=datetime.now(timezone.utc),
    ))
    db.commit()
    return Response(status_code=204)



# --- Account data rights ---

class DeleteAccountRequest(BaseModel):
    confirm_email: str = Field(max_length=320)


@router.get("/me/export")
def export_my_account(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return Response(
        content=account_service.export_account(db, current_user),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="careerpilot-export.zip"'},
    )


@router.delete("/me", status_code=204)
def delete_my_account(
    request: DeleteAccountRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if request.confirm_email.strip().lower() != current_user.email.lower():
        raise HTTPException(status_code=400, detail="Type your account email exactly to confirm deletion.")
    account_service.delete_account(db, current_user)
    result = Response(status_code=204)
    clear_session_cookie(result)
    return result
