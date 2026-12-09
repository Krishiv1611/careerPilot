
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field
from datetime import datetime, timedelta, timezone
import hashlib
import secrets

from models.database import get_db
from models.user_model import User
from utils.auth import get_password_hash, verify_password, create_access_token, get_current_user, ACCESS_TOKEN_EXPIRE_MINUTES
from services.auth_security_service import LoginThrottle, validate_password

from config import get_settings
from services import email_service, usage
from models.auth_token_model import AuthToken

router = APIRouter(prefix="/auth", tags=["Authentication"])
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
    
    class Config:
        from_attributes = True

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
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    settings = get_settings()
    cookie_secure = settings.cookie_secure
    cookie_same_site = settings.cookie_samesite
    response.set_cookie(
        key="careerpilot_session",
        value=access_token,
        httponly=True,
        secure=cookie_secure,
        samesite=cookie_same_site,
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    return {"authenticated": True}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("careerpilot_session", path="/")
    return {"authenticated": False}

@router.get("/me", response_model=UserResponse)
def read_users_me(current_user: User = Depends(get_current_user)):
    return current_user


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


def _consume_token(db: Session, token: str, purpose: str) -> User:
    row = db.query(AuthToken).filter(
        AuthToken.token_hash == _hash_token(token),
        AuthToken.purpose == purpose,
    ).first()
    expires_at = row.expires_at if row else None
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if not row or row.used_at is not None or expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="This link is invalid or has expired. Request a new one.")
    row.used_at = datetime.now(timezone.utc)
    return db.get(User, row.user_id)


@router.post("/password/forgot", status_code=202)
def forgot_password(request: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Always 202 so the response never reveals whether an account exists."""
    user = db.query(User).filter(func.lower(User.email) == request.email.strip().lower()).first()
    if user:
        token = _issue_token(db, user, "reset", RESET_TTL)
        link = f"{get_settings().frontend_url}/reset-password?token={token}"
        email_service.send(
            user.email,
            "Reset your CareerPilot password",
            "Someone asked to reset the password for this CareerPilot account.\n\n"
            f"Reset it here (valid for 30 minutes): {link}\n\n"
            "If this wasn't you, ignore this email. Your password stays the same.",
        )
    return {"status": "accepted"}


@router.post("/password/reset", status_code=204)
def reset_password(request: ResetPasswordRequest, db: Session = Depends(get_db)):
    try:
        password = validate_password(request.new_password)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    user = _consume_token(db, request.token, "reset")
    user.hashed_password = get_password_hash(password)
    user.token_version = (user.token_version or 0) + 1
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
    user = _consume_token(db, request.token, "verify")
    user.email_verified_at = user.email_verified_at or datetime.now(timezone.utc)
    db.commit()
    return Response(status_code=204)

