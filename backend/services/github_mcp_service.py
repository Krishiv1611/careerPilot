from datetime import datetime, timedelta, timezone
from hashlib import sha256
from urllib.parse import urlencode

import httpx
import requests
from jose import JOSEError, JWTError, jwt

from config import get_settings


GITHUB_API_URL = "https://api.github.com"
DEFAULT_MCP_URL = "https://api.githubcopilot.com/mcp/"
GITHUB_AUTH_URL = "https://github.com/login/oauth/access_token"
INSTALL_STATE_TTL = timedelta(minutes=15)


class GitHubAuthorizationError(ValueError):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


def github_mcp_configured():
    settings = get_settings()
    required_values = (
        settings.github_app_id,
        settings.github_app_slug,
        settings.github_app_private_key,
        settings.github_client_id,
        settings.github_client_secret,
        settings.secret_key,
    )
    return all(required_values)


def build_installation_url(user_id: int, session: str, nonce: str) -> str:
    if not github_mcp_configured():
        raise ValueError("Private GitHub repositories are unavailable on this deployment.")

    now = datetime.now(timezone.utc)
    state = jwt.encode({
        "user_id": user_id,
        "purpose": "github_install",
        "binding": _state_binding(session, nonce),
        "iat": now,
        "exp": now + INSTALL_STATE_TTL,
    }, get_settings().secret_key, algorithm="HS256")
    query = urlencode({"state": state})
    return f"https://github.com/apps/{get_settings().github_app_slug}/installations/new?{query}"


def check_installation_state(state: str, user_id: int, session: str, nonce: str) -> None:
    try:
        payload = jwt.decode(state, get_settings().secret_key or "", algorithms=["HS256"], options={"require_exp": True})
    except JWTError as error:
        raise GitHubAuthorizationError("invalid_state") from error

    if (payload.get("purpose") != "github_install" or payload.get("user_id") != user_id
            or payload.get("binding") != _state_binding(session, nonce)):
        raise GitHubAuthorizationError("invalid_state")


def _state_binding(session: str, nonce: str) -> str:
    return sha256(f"{session}:{nonce}".encode()).hexdigest()


def authorize_installation(code: str, installation_id: int | None) -> tuple[int, str]:
    """Use a short-lived OAuth token to prove the user owns a personal installation."""
    settings = get_settings()
    if not github_mcp_configured():
        raise GitHubAuthorizationError("not_configured")
    try:
        with httpx.Client(timeout=8) as client:
            token = client.post(GITHUB_AUTH_URL, headers={"Accept": "application/json"}, data={
                "client_id": settings.github_client_id,
                "client_secret": settings.github_client_secret,
                "code": code,
            }).raise_for_status().json().get("access_token")
            if not token:
                raise GitHubAuthorizationError("authorization_failed")

            headers = _token_headers(token)
            user = client.get(f"{GITHUB_API_URL}/user", headers=headers).raise_for_status().json()
            page = 1
            while True:
                response = client.get(f"{GITHUB_API_URL}/user/installations", headers=headers,
                                      params={"per_page": 100, "page": page}).raise_for_status()
                for installation in response.json().get("installations", []):
                    account = installation.get("account") or {}
                    if (
                        (installation_id is None or installation.get("id") == installation_id)
                        and str(installation.get("app_id")) == settings.github_app_id
                        and not installation.get("suspended_at")
                        and account.get("type") == "User"
                        and user.get("id") is not None and account.get("id") == user["id"]
                        and account.get("login")
                    ):
                        return installation["id"], account["login"]
                if "next" not in response.links:
                    break
                page += 1
    except GitHubAuthorizationError:
        raise
    except (httpx.HTTPError, ValueError, TypeError, AttributeError, KeyError) as error:
        raise GitHubAuthorizationError("github_unavailable") from error
    raise GitHubAuthorizationError("installation_not_authorized")


def uninstall_installation(installation_id: int) -> bool:
    try:
        with httpx.Client(timeout=8) as client:
            response = client.delete(f"{GITHUB_API_URL}/app/installations/{installation_id}", headers=_app_headers())
        return response.status_code in {204, 404}
    except (httpx.HTTPError, JOSEError, ValueError, TypeError):
        return False


def create_installation_token(installation_id):
    response = requests.post(
        f"{GITHUB_API_URL}/app/installations/{installation_id}/access_tokens",
        headers=_app_headers(),
        timeout=20,
    )
    response.raise_for_status()
    return response.json()["token"]


def list_installation_repositories(token):
    response = requests.get(
        f"{GITHUB_API_URL}/installation/repositories",
        headers=_token_headers(token),
        params={"per_page": 100},
        timeout=20,
    )
    response.raise_for_status()

    repositories = []
    for repository in response.json().get("repositories", []):
        repositories.append({
            "full_name": repository["full_name"],
            "owner": repository["owner"]["login"],
            "name": repository["name"],
            "url": repository["html_url"],
            "description": repository.get("description"),
            "private": repository["private"],
        })
    return repositories


async def fetch_repository_evidence(token, repository):
    owner, name = repository["full_name"].split("/", 1)

    readme = await _call_mcp_tool(
        token,
        "get_file_contents",
        {"owner": owner, "repo": name, "path": "README.md"},
    )
    tree = await _call_mcp_tool(
        token,
        "get_repository_tree",
        {"owner": owner, "repo": name, "recursive": True},
    )

    return {
        "owner": owner,
        "name": name,
        "url": repository["url"],
        "readme": readme,
        "files": [tree],
        "retrieved_with": "official_github_mcp",
    }


async def _call_mcp_tool(token, tool_name, arguments):
    import httpx
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    headers = {
        "Authorization": f"Bearer {token}",
        "User-Agent": "CareerPilot",
    }
    async with httpx.AsyncClient(headers=headers, timeout=30) as http_client:
        async with streamable_http_client(
            get_settings().github_mcp_url or DEFAULT_MCP_URL,
            http_client=http_client,
        ) as streams:
            read_stream, write_stream = streams[0], streams[1]
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments=arguments)
                return _mcp_result_text(result)


def _mcp_result_text(result):
    structured = getattr(result, "structuredContent", None)
    if structured is None:
        structured = getattr(result, "structured_content", None)
    if structured:
        return str(structured)

    text_parts = []
    for item in getattr(result, "content", []):
        if hasattr(item, "text"):
            text_parts.append(item.text)
    return "\n".join(text_parts)


def _app_headers():
    now = datetime.now(timezone.utc)
    private_key = (get_settings().github_app_private_key or "").replace("\\n", "\n")
    app_token = jwt.encode(
        {
            "iat": now - timedelta(seconds=30),
            "exp": now + timedelta(minutes=9),
            "iss": get_settings().github_app_id,
        },
        private_key,
        algorithm="RS256",
    )
    return {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {app_token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "CareerPilot",
    }


def _token_headers(token):
    return {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "CareerPilot",
    }
