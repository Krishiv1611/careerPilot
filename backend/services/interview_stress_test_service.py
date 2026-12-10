import re


PRACTICE_TOPICS = (
    (
        "performance",
        re.compile(r"\b(?:profil\w+|optimi[sz]\w+|latency|throughput|benchmark\w+)\b", re.IGNORECASE),
        "How would you isolate a latency or throughput bottleneck and measure the impact of a change?",
        ("Describe the baseline and workload.", "Explain how you isolated the bottleneck.", "Discuss how you would verify the result and guard against regressions."),
    ),
    (
        "containers",
        re.compile(r"\b(?:docker|containers?|containeri\w+|microservices?)\b", re.IGNORECASE),
        "How would you package a service, configure it per environment, and verify a deployment?",
        ("Walk through the build and startup path.", "Explain how configuration and secrets reach the service.", "Describe health checks and how you would recover a failed release."),
    ),
    (
        "apis",
        re.compile(r"\b(?:fastapi|rest api|endpoints?)\b", re.IGNORECASE),
        "How would you make an API endpoint reliable when a dependency slows down?",
        ("Explain what is on the request path.", "Describe timeouts and resource limits.", "Explain how you would test the failure case."),
    ),
    (
        "databases",
        re.compile(r"\b(?:postgres(?:ql)?|sql|data(?:base|bases)|index(?:es|ing)?)\b", re.IGNORECASE),
        "How would you investigate a slow database query before choosing an index?",
        ("Describe the query and its access pattern.", "Explain how a query plan would guide the decision.", "Discuss write overhead and how you would measure the trade-off."),
    ),
    (
        "orchestration",
        re.compile(r"\b(?:kubernetes|k8s|helm|pods?)\b", re.IGNORECASE),
        "How would you diagnose a service that repeatedly restarts after a rollout?",
        ("Explain which deployment events and logs you would inspect.", "Discuss how you would distinguish a failing probe from resource pressure.", "Describe a safe recovery and a follow-up test."),
    ),
    (
        "caching",
        re.compile(r"\b(?:redis|cach(?:e|es|ed|ing))\b", re.IGNORECASE),
        "How would you choose a cache invalidation strategy for data that changes frequently?",
        ("Describe what goes in the cache and how keys are formed.", "Discuss freshness and what happens on a miss.", "Explain how you would check for stale data or excessive load."),
    ),
    (
        "testing",
        re.compile(r"\b(?:pytest|unit tests?|integration tests?|regression tests?|automated testing|ci/cd)\b", re.IGNORECASE),
        "How would you show that a regression test catches the bug it was written for?",
        ("Describe the smallest reproducible case.", "Show how the assertion fails before the fix.", "Discuss what the test leaves uncovered."),
    ),
)


def generate_resume_defense_matrix(resume_text: str, job_description: str, company: str = "") -> dict:
    """Select practice topics and prompts using the resume and job posting text."""
    resume_lines = _source_lines(resume_text)
    job_lines = _source_lines(job_description)
    questions = []

    for topic, pattern, question, checklist in PRACTICE_TOPICS:
        resume_excerpt = next((line for line in resume_lines if pattern.search(line)), None)
        job_excerpt = next((line for line in job_lines if pattern.search(line)), None)
        if resume_excerpt or job_excerpt:
            questions.append({
                "topic": topic,
                "question": question,
                "resume_excerpt": resume_excerpt,
                "job_excerpt": job_excerpt,
                "answer_checklist": checklist,
            })

    # Prioritize topics that occur in both documents, then resume claims, then job-only topics.
    questions.sort(key=lambda item: (
        not item["resume_excerpt"],
        not item["job_excerpt"],
    ))
    if not questions and (resume_lines or job_lines):
        questions.append({
            "topic": "project",
            "question": "What example from your work best prepares you for this role?",
            "resume_excerpt": None,
            "job_excerpt": next(iter(job_lines), None),
            "answer_checklist": (
                "Choose a relevant project, class assignment, or internship.",
                "Explain your own contribution and one trade-off.",
                "Describe the outcome and how you checked it.",
            ),
        })

    return {"kind": "practice_topics", "provenance": "rule:topic-detector-v1", "company": company or None,
            "topics": questions[:5]}


def _source_lines(text: str) -> list[str]:
    return [
        re.sub(r"^[\s*\-]+", "", line).strip()
        for line in text.splitlines()
        if line.strip()
    ]
