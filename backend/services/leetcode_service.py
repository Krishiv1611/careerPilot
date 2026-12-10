import httpx

from services.connector_result import ConnectorResult, classify_http_failure, connector_result


LEETCODE_GRAPHQL_URL = "https://leetcode.com/graphql"
LEETCODE_QUERY = """
query getUserProfile($username: String!) {
  matchedUser(username: $username) {
    username
    profile { ranking }
    submitStats { acSubmissionNum { difficulty count } }
  }
}
"""


def fetch_leetcode_stats(username: str, *, transport: httpx.BaseTransport | None = None) -> ConnectorResult:
    """Read public LeetCode statistics without making claims on the user's behalf."""
    payload = {"query": LEETCODE_QUERY, "variables": {"username": username.strip().lstrip("@")}}
    headers = {"User-Agent": "CareerPilot", "Referer": "https://leetcode.com"}
    try:
        with httpx.Client(headers=headers, timeout=8, transport=transport) as client:
            response = client.post(LEETCODE_GRAPHQL_URL, json=payload)
        if response.status_code != 200:
            return classify_http_failure(response, resource_lookup=False)
        result = response.json()
        errors = result.get("errors") or []
        if errors:
            messages = [str(error.get("message", "")).casefold() for error in errors]
            if any("user does not exist" in message or "user not found" in message for message in messages):
                return connector_result("not_found")
            return connector_result("upstream_error")

        user = result["data"]["matchedUser"]
        if user is None:
            return connector_result("not_found")
        submissions = user["submitStats"]["acSubmissionNum"]
        counts = {item["difficulty"]: item["count"] for item in submissions}
        return connector_result("ok", {
            "username": user["username"],
            "ranking": (user.get("profile") or {}).get("ranking"),
            "total_solved": counts.get("All", 0),
            "easy_solved": counts.get("Easy", 0),
            "medium_solved": counts.get("Medium", 0),
            "hard_solved": counts.get("Hard", 0),
        })
    except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
        return connector_result("upstream_error")
