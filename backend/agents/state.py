from typing import Literal, TypedDict


CareerTask = Literal[
    "analyze_resume",
    "rank_github_evidence",
]


class CareerWorkflowState(TypedDict, total=False):
    task: CareerTask

    role: str
    location: str | None
    employment_type: str | None
    job_search_result: dict

    resume_text: str
    current_resume_text: str
    job_description: str
    instruction: str
    resume_analysis: dict
    resume_edit_result: dict

    missing_skills: list[str]
    repository_evidence: list[dict]
    github_project_result: dict

    handled_by: str
