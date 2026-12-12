from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ResumeResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: int
    user_name: str | None = None
    raw_text: str
    extracted_skills: list[str] | None = None
    skill_categories: dict[str, list[str]] | None = None
    experience: str | None = None
    education: str | None = None
    original_filename: str | None = None
    file_type: str = "pdf"
    stored_filename: str | None = None
    created_at: datetime


class JobResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    company: str
    location: str | None = None
    employment_type: str | None = None
    experience_level: str | None = None
    skills: list[str] | None = None
    description: str | None = None
    salary_range: str | None = None
    url: str | None = None
    posted_date: date | None = None
    source: str | None = None
    verification_status: str = "stored"
    fetched_at: datetime | None = None
    user_state: str | None = None
    job_health: dict[str, Any] | None = None
    facts: dict[str, Any] | None = None
    signals: dict[str, Any] | None = None
    posted_at: datetime | None = None
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None
    closed_at: datetime | None = None


class ApplicationCreateModel(BaseModel):
    job_id: str
    resume_id: str | None = None
    resume_version_id: str | None = None
    confirmed: bool = False


class ApplicationStatusUpdateModel(BaseModel):
    status: str
    next_action: str | None = None
    notes: str | None = None
    deadline: datetime | None = None
    follow_up_at: datetime | None = None


class ApplicationDetailsUpdateModel(BaseModel):
    next_action: str | None = None
    notes: str | None = None
    deadline: datetime | None = None
    follow_up_at: datetime | None = None


class ApplicationResumeLinkModel(BaseModel):
    resume_version_id: str = Field(min_length=1, max_length=64)


class ScreeningGuidanceModel(BaseModel):
    question: str
    how_to_answer: str


class OutreachEmailModel(BaseModel):
    subject: str
    body: str


class ApplicationPackResponseModel(BaseModel):
    provenance: Literal["template"]
    cover_letter_text: str
    outreach_note_300: str
    linkedin_connection_note: str
    alumni_casual_note: str
    cold_email_pitch: OutreachEmailModel
    character_count: int
    screening_guidance: list[ScreeningGuidanceModel]


class PracticeTopicModel(BaseModel):
    topic: str
    question: str
    resume_excerpt: str | None
    job_excerpt: str | None
    answer_checklist: list[str]


class PracticeTopicsResponseModel(BaseModel):
    kind: Literal["practice_topics"]
    provenance: Literal["rule:topic-detector-v1"]
    company: str | None = None
    topics: list[PracticeTopicModel]
    context: dict[str, str | None]


class ApplicationJobSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    company: str
    location: str | None = None
    url: str | None = None
    description: str | None = None


class ApplicationResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: int
    resume_id: str | None = None
    resume_version_id: str | None = None
    job_id: str | None = None
    job: ApplicationJobSummary | None = None
    status: str
    status_source: str
    next_action: str | None = None
    deadline: datetime | None = None
    follow_up_at: datetime | None = None
    notes: str | None = None
    timeline: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
