"""Password hashing and revocable session tokens.

A session is a signed JWT in an HttpOnly cookie. Its subject identifies one
account lifetime. Bumping `token_version` revokes every session for that account.
"""
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from config import get_settings
from services.auth_security_service import validate_secret_key


SECRET_KEY = get_settings().secret_key
if not SECRET_KEY:
    raise ValueError("SECRET_KEY environment variable is required.")
SECRET_KEY = validate_secret_key(SECRET_KEY)
ALGORITHM = "HS256"
COOKIE_NAME = "careerpilot_session"
REFRESH_WINDOW = timedelta(days=1)

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password):
    return pwd_context.hash(password)


def session_lifetime() -> timedelta:
    return timedelta(days=get_settings().session_days)


def create_session_token(user, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    payload = {
        "sub": user.session_subject,
        "tv": user.token_version or 0,
        "iat": int(now.timestamp()),
        "exp": int((now + session_lifetime()).timestamp()),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_session_token(token: str | None) -> dict | None:
    if not token:
        return None
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], options={"require_exp": True, "require_sub": True})
    except JWTError:
        return None


def set_session_cookie(response: Response, user) -> None:
    settings = get_settings()
    response.set_cookie(
        key=COOKIE_NAME,
        value=create_session_token(user),
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=int(session_lifetime().total_seconds()),
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")


from models.database import get_db  # noqa: E402
from models.user_model import User  # noqa: E402


def user_from_session(db: Session, token: str | None):
    """Return (user, payload) for a valid, unrevoked session token, else (None, None)."""
    payload = decode_session_token(token)
    if not payload or not payload.get("sub"):
        return None, None
    user = db.query(User).filter(User.session_subject == payload["sub"]).first()
    if user is None or payload.get("tv") != user.token_version:
        return None, None
    return user, payload


async def get_current_user(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
):
    user, payload = user_from_session(db, token or request.cookies.get(COOKIE_NAME))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has ended. Sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    request.state.session_expires_at = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    return user


def session_needs_refresh(request: Request) -> bool:
    expires_at = getattr(request.state, "session_expires_at", None)
    return expires_at is not None and expires_at - datetime.now(timezone.utc) < REFRESH_WINDOW
