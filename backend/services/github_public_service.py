from collections import Counter
import re

import httpx

from config import get_settings
from services.connector_result import ConnectorResult, classify_http_failure, connector_result


REPOSITORY_SAMPLE_LIMIT = 30


def fetch_github_summary(username: str, *, transport: httpx.BaseTransport | None = None) -> ConnectorResult:
    """Fetch a public profile and a bounded sample of its public repositories."""
    username = username.strip().lstrip("@")
    if not re.fullmatch(r"[a-zA-Z0-9-]{1,39}", username):
        return connector_result("not_found")

    headers = {"Accept": "application/vnd.github+json", "User-Agent": "CareerPilot"}
    token = get_settings().github_token
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with httpx.Client(base_url="https://api.github.com", headers=headers, timeout=8, transport=transport) as client:
            profile_response = client.get(f"/users/{username}")
            if profile_response.status_code != 200:
                return classify_http_failure(profile_response)
            profile = profile_response.json()
            response = client.get(f"/users/{username}/repos", params={"type": "owner", "sort": "updated",
                                                                   "per_page": REPOSITORY_SAMPLE_LIMIT})
            if response.status_code != 200:
                return classify_http_failure(response, resource_lookup=False)
            repos = response.json()

        projects = [
            {"name": repo["name"], "description": repo.get("description") or "",
             "stars": int(repo.get("stargazers_count") or 0), "language": repo.get("language"), "url": repo.get("html_url")}
            for repo in repos if repo.get("private") is False and not repo.get("fork")
        ]
        counts = Counter(project["language"] for project in projects if project["language"])
        projects.sort(key=lambda project: (-project["stars"], project["name"]))
        return connector_result("ok", {
            "username": profile["login"],
            "public_repos": int(profile["public_repos"]),
            "sample_limit": REPOSITORY_SAMPLE_LIMIT,
            "sample_size": len(projects),
            "total_stars": sum(project["stars"] for project in projects),
            "top_languages": [language for language, _ in counts.most_common(4)],
            "top_projects": projects[:5],
        })
    except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
        return connector_result("upstream_error")


def format_github_bullet(summary: dict) -> str:
    """Describe the public sample for a profile with independently verified ownership."""
    sample = summary.get("sample_size", 0)
    if not sample:
        return ""
    stars = summary.get("total_stars", 0)
    languages = summary.get("top_languages") or []
    portfolio = f"GitHub portfolio sample: {sample} public {'repository' if sample == 1 else 'repositories'}"
    if languages:
        portfolio += f" using {', '.join(languages)}"
    if stars:
        portfolio += f" with {stars} {'star' if stars == 1 else 'stars'} across the sample"
    return portfolio + "."
