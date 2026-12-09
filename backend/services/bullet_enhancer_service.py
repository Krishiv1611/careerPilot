import re

from services.resume_text_signals import BULLET_MARKER, MEASURE_PATTERN

CLEARER_OPENINGS = {
    "worked on": "Contributed to",
    "helped with": "Contributed to",
    "fixed": "Resolved",
    "created": "Created",
}

TECH_PROPER_CASING = {
    "python": "Python",
    "fastapi": "FastAPI",
    "react": "React",
    "redis": "Redis",
    "docker": "Docker",
    "sql": "SQL",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "aws": "AWS",
    "gcp": "GCP",
    "azure": "Azure",
    "kubernetes": "Kubernetes",
    "graphql": "GraphQL",
    "typescript": "TypeScript",
    "javascript": "JavaScript",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "mongodb": "MongoDB",
    "api": "API",
    "apis": "APIs",
    "rest": "REST",
    "ci/cd": "CI/CD",
}


def enhance_bullet_star(bullet: str, target_role: str = "") -> dict:
    """Polish wording and return prompts for facts the candidate can supply."""
    raw_bullet = bullet or ""
    clean = BULLET_MARKER.sub("", raw_bullet.strip(), count=1)
    clean = re.sub(r"^(?:I|We)\s+", "", clean, flags=re.IGNORECASE).strip()
    has_measure = bool(MEASURE_PATTERN.search(clean))

    for weak, clear in CLEARER_OPENINGS.items():
        pattern = r"^" + re.escape(weak) + r"\b"
        if re.match(pattern, clean, re.IGNORECASE):
            clean = re.sub(pattern, clear, clean, count=1, flags=re.IGNORECASE)
            break

    for word, proper in TECH_PROPER_CASING.items():
        clean = re.sub(r"\b" + re.escape(word) + r"\b", proper, clean, flags=re.IGNORECASE)

    enhanced = clean[0].upper() + clean[1:] if clean else ""
    if enhanced and enhanced[-1].isalnum():
        enhanced += "."

    action_verb = enhanced.split(maxsplit=1)[0].rstrip(".") if enhanced else ""
    result_prompt = (
        "Check that the measurement reflects the result you observed."
        if has_measure
        else "Add the outcome you observed, with a measurement if you have one."
    )

    return {
        "original_bullet": raw_bullet,
        "enhanced_bullet": enhanced,
        "action_verb": action_verb,
        "metric_detected": has_measure,
        "framework_breakdown": {
            "situation": "",
            "task": "",
            "action": action_verb,
            "result": result_prompt if enhanced else "",
        },
    }
