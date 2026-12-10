from collections import Counter
import json
import re
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from services.growth_blueprint_database import get_skill_blueprint


def build_growth_plan(resume_versions):
    gap_counts = Counter()
    display_names = {}

    for version in resume_versions:
        skills = {}
        for skill in version.get("missing_skills") or []:
            if skill and (label := skill.strip()):
                skills.setdefault(label.casefold(), label)
        gap_counts.update(skills.keys())
        for key, label in skills.items():
            display_names.setdefault(key, label)

    plan = []
    for key, job_count in gap_counts.most_common(3):
        skill = display_names[key]
        blueprint = get_skill_blueprint(key)
        plan.append({
            "skill": skill,
            "skill_key": key,
            "job_count": job_count,
            "blueprint_title": blueprint["title"] if blueprint else None,
            "blueprint_available": blueprint is not None,
            "next_action": (
                f"Build a small project using {skill} and save a link as evidence of your work."
            ),
            "completion_rule": (
                "Add a link to your work or confirm that you finished it elsewhere."
            ),
        })

    return plan


def complete_growth_priority(evidence_url="", external_confirmation=False):
    evidence_url = evidence_url.strip()
    if evidence_url:
        try:
            url = urlsplit(evidence_url)
            valid_url = url.scheme in {"https", "http"} and url.hostname and not url.username and not url.password
        except ValueError:
            valid_url = False
        if not valid_url:
            raise ValueError("Enter an evidence link that starts with http:// or https://.")
    if not evidence_url and not external_confirmation:
        raise ValueError("Add an evidence link or explicitly confirm completion outside CareerPilot.")

    return {
        "status": "completed",
        "completion_source": "evidence_link" if evidence_url else "external_confirmation",
        "evidence_url": evidence_url or None,
    }


def _extract_github_owner_repo(repo_url: str):
    match = re.fullmatch(
        r"https://github\.com/([a-zA-Z0-9-]{1,39})/([a-zA-Z0-9_.-]{1,104})/?",
        repo_url.strip(),
        flags=re.IGNORECASE,
    )
    if match:
        owner, raw_name = match.groups()
        name = raw_name.removesuffix(".git")
        if name.strip("."):
            return owner, name
    return None, None


def _fetch_repo_meta(owner: str, repo: str) -> dict:
    url = f"https://api.github.com/repos/{owner}/{repo}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "CareerPilot-CodeInspector/1.0", "Accept": "application/vnd.github.v3+json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return {}
        raise


def _fetch_repo_contents(owner: str, repo: str) -> list[str]:
    url = f"https://api.github.com/repos/{owner}/{repo}/contents"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "CareerPilot-CodeInspector/1.0", "Accept": "application/vnd.github.v3+json"},
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        items = json.loads(resp.read().decode())
        return [item.get("name", "") for item in items if isinstance(item, dict)] if isinstance(items, list) else []


def verify_github_growth_submission(repo_url: str, required_skill: str) -> dict:
    """Compare names in a public repository root with a curated project blueprint."""
    owner, repo = _extract_github_owner_repo(repo_url)
    result = {"verified": False, "reasons": [], "detected_files": [], "matched_files": []}
    if not owner or not repo:
        result["reasons"] = ["Enter a public repository URL in the form https://github.com/owner/repo."]
        return result

    blueprint = get_skill_blueprint(required_skill)
    if not blueprint:
        result["reasons"] = ["This skill has no file checklist. You can still save a link to your work."]
        return result

    try:
        meta = _fetch_repo_meta(owner, repo)
        if not meta or not meta.get("name"):
            result["reasons"] = ["GitHub could not find the repository publicly. Check the link and its visibility."]
            return result
        contents = _fetch_repo_contents(owner, repo)
    except (OSError, ValueError):
        result["reasons"] = ["GitHub could not return the repository files. Try again or save the evidence link."]
        return result

    expected = [name.casefold() for name in blueprint["required_files"]]
    matched = []
    for name in contents:
        if not name:
            continue
        normalized = name.casefold()
        stem = normalized.rsplit(".", 1)[0]
        if any(
            clue == normalized
            or ("." not in clue and clue in re.split(r"[-_]", stem))
            for clue in expected
        ):
            matched.append(name)

    result["detected_files"] = [name for name in contents if name]
    result["matched_files"] = matched
    result["verified"] = bool(matched)
    if matched:
        result["reasons"].append("These root entry names matched the project checklist.")
    else:
        result["reasons"].append(f"Missing matching root entries. Checklist entries include {', '.join(blueprint['required_files'])}.")

    if meta.get("fork"):
        result["reasons"].append("GitHub identifies this repository as a fork. Record your own contribution separately.")
    return result
