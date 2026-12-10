from datetime import datetime, timezone
import re
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from models.database import get_db
from models.github_connection_model import GitHubConnection
from models.platform_account_model import PlatformAccount
from models.user_model import User
from services.github_public_service import fetch_github_summary, format_github_bullet
from services.http_cache import get_or_fetch
from services.leetcode_service import fetch_leetcode_stats
from services.linkedin_pdf_service import parse_linkedin_text_profile
from utils.auth import get_current_user

router = APIRouter(prefix="/connectors", tags=["Platform Connectors"])
Provider = Literal["github", "leetcode"]
PROFILE_TTL_S = 900
HANDLE_PATTERNS = {"github": r"[a-z0-9-]{1,39}", "leetcode": r"[a-zA-Z0-9_-]{1,40}"}


class HandleRequest(BaseModel):
    handle: str = Field(min_length=1, max_length=64)


class LinkedInTextRequest(BaseModel):
    text: str


@router.get("")
def list_platform_accounts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    accounts = db.scalars(select(PlatformAccount).where(PlatformAccount.user_id == current_user.id)
                          .order_by(PlatformAccount.provider)).all()
    binding = _github_binding(db, current_user.id)
    return [_response(account, binding) for account in accounts]


@router.put("/{provider}")
def save_platform_account(
    provider: Provider,
    request: HandleRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    handle = request.handle.strip().lstrip("@")
    if provider == "github":
        handle = handle.casefold()
    if not re.fullmatch(HANDLE_PATTERNS[provider], handle):
        raise HTTPException(status_code=422, detail="Enter a valid profile handle.")

    fields, binding = _snapshot_fields(db, current_user.id, provider, handle)
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    query = insert(PlatformAccount).values(id=str(uuid4()), user_id=current_user.id, provider=provider, **fields)
    query = query.on_conflict_do_update(index_elements=[PlatformAccount.user_id, PlatformAccount.provider],
                                        set_=fields).returning(PlatformAccount)
    account = db.scalars(query, execution_options={"populate_existing": True}).one()
    result = _response(account, binding)
    db.commit()
    return result


@router.post("/{provider}/refresh")
def refresh_platform_account(
    provider: Provider,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    account = db.scalar(_account_query(current_user.id, provider))
    if account is None:
        raise HTTPException(status_code=404, detail="No profile is linked for this provider.")
    account_id, handle = account.id, account.handle
    fields, binding = _snapshot_fields(db, current_user.id, provider, handle)
    updated = db.scalar(update(PlatformAccount).where(
        PlatformAccount.id == account_id, PlatformAccount.user_id == current_user.id, PlatformAccount.handle == handle,
    ).values(**fields).returning(PlatformAccount))
    if updated is None:
        raise HTTPException(status_code=409, detail="The linked profile changed. Try again.")
    result = _response(updated, binding)
    db.commit()
    return result


@router.delete("/{provider}", status_code=204)
def delete_platform_account(
    provider: Provider,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    account = db.scalar(_account_query(current_user.id, provider))
    if account is not None:
        db.delete(account)
        db.commit()
    return Response(status_code=204)


def _account_query(user_id: int, provider: Provider):
    return select(PlatformAccount).where(PlatformAccount.user_id == user_id, PlatformAccount.provider == provider)


def _snapshot_fields(db: Session, user_id: int, provider: Provider, handle: str):
    fetch = fetch_github_summary if provider == "github" else fetch_leetcode_stats
    result = get_or_fetch(f"{provider}:{handle}", PROFILE_TTL_S, lambda: fetch(handle))
    title = "GitHub" if provider == "github" else "LeetCode"
    if result["status"] == "not_found":
        raise HTTPException(status_code=404, detail=f"The {title} profile was not found.")
    if result["status"] == "rate_limited":
        retry = result["retry_after"] or 60
        raise HTTPException(status_code=429, detail=f"{title} is rate limiting requests. Try again in {retry} seconds.",
                            headers={"Retry-After": str(retry)})
    if result["status"] != "ok" or result["data"] is None:
        raise HTTPException(status_code=502, detail=f"{title} could not load this profile. Try again.")

    binding = _github_binding(db, user_id) if provider == "github" else None
    return {"handle": handle, "last_snapshot": result["data"], "verified_at": _verified_at(handle, binding),
            "fetched_at": datetime.now(timezone.utc)}, binding


def _github_binding(db: Session, user_id: int) -> GitHubConnection | None:
    return db.scalar(select(GitHubConnection).where(GitHubConnection.user_id == user_id,
                                                  GitHubConnection.oauth_verified_at.is_not(None)))


def _verified_at(handle: str, binding: GitHubConnection | None) -> datetime | None:
    if binding and binding.account_login and binding.account_login.casefold() == handle.casefold():
        return binding.oauth_verified_at
    return None


def _response(account: PlatformAccount, binding: GitHubConnection | None) -> dict:
    verified = _verified_at(account.handle, binding) if account.provider == "github" else None
    snapshot = dict(account.last_snapshot)
    if verified and (bullet := format_github_bullet(snapshot)):
        snapshot["bullet_point"] = bullet
    return {"id": account.id, "provider": account.provider, "handle": account.handle,
            "verified_at": _utc(verified), "fetched_at": _utc(account.fetched_at), "last_snapshot": snapshot}


def _utc(value: datetime | None) -> datetime | None:
    return value.replace(tzinfo=timezone.utc) if value is not None and value.tzinfo is None else value


@router.post("/linkedin")
def import_linkedin_profile(
    request: LinkedInTextRequest,
    current_user: User = Depends(get_current_user),
):
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="LinkedIn profile text cannot be empty.")
    profile = parse_linkedin_text_profile(request.text)
    return profile
