from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from models.match_model import MatchResult
from services.matching_service import match_resume_to_job


REPORT_VERSION = 1
FIT_KEY = (MatchResult.user_id, MatchResult.resume_version_key, MatchResult.job_id)


def compute_fit_report(db: Session, *, user, job, resume=None, resume_version=None) -> MatchResult:
    """Recompute and upsert a Fit Report in the caller's transaction."""
    if resume_version is not None:
        resume_id = resume_version.resume_id
        resume_ref = resume_version.id
        resume_text = resume_version.content
    elif resume is not None:
        resume_id = resume.id
        resume_ref = f"resume:{resume_id}"
        resume_text = resume.raw_text
    else:
        raise ValueError("A resume or resume version is required.")

    description = job.description
    if resume_version is not None and resume_version.job_id == job.id:
        description = resume_version.job_description or description
    analysis = match_resume_to_job(resume_text, description, job_title=job.title)
    updated = {
        **analysis,
        "eligible": analysis["eligibility_status"] == "eligible",
        "report_version": REPORT_VERSION,
        "created_at": datetime.now(timezone.utc),
    }
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    statement = insert(MatchResult).values(
        id=str(uuid4()), user_id=user.id, job_id=job.id, resume_id=resume_id, resume_version_key=resume_ref, **updated,
    ).on_conflict_do_update(index_elements=FIT_KEY, set_=updated).returning(MatchResult)
    return db.scalars(statement, execution_options={"populate_existing": True}).one()


def find_fit_report(db: Session, *, user_id: int, job_id: str, resume_ref: str) -> MatchResult | None:
    return db.scalar(select(MatchResult).where(
        MatchResult.user_id == user_id,
        MatchResult.job_id == job_id,
        MatchResult.resume_version_key == resume_ref,
        MatchResult.report_version == REPORT_VERSION,
    ))


def fit_report_response(match: MatchResult) -> dict:
    computed_at = match.created_at
    if computed_at.tzinfo is None:
        computed_at = computed_at.replace(tzinfo=timezone.utc)
    return format_fit_report(
        job_id=match.job_id,
        resume_ref=match.resume_version_key,
        computed_at=computed_at,
        required=match.must_have_skills,
        requirements=match.requirements,
        evidence_map=match.evidence_map,
        checks=match.resume_checks,
        score=match.resume_check_score,
        eligibility={"status": match.eligibility_status, "reasons": match.eligibility_reasons},
    )


def fit_preview_for_version(version, analysis=None) -> dict:
    """Review a version created from pasted text before a job record exists."""
    if analysis is None:
        analysis = match_resume_to_job(version.content, version.job_description)
    return format_fit_report(
        job_id=None,
        resume_ref=version.id,
        computed_at=datetime.now(timezone.utc),
        required=analysis["must_have_skills"],
        requirements=analysis["requirements"],
        evidence_map=analysis["evidence_map"],
        checks=analysis["resume_checks"],
        score=analysis["resume_check_score"],
        eligibility={"status": analysis["eligibility_status"], "reasons": analysis["eligibility_reasons"]},
    )


def format_fit_report(*, job_id, resume_ref, computed_at, required, requirements, evidence_map, checks, score, eligibility=None) -> dict:
    def skill_result(skill: str) -> dict:
        evidence = evidence_map.get(skill) or []
        return {"requirement": skill, "status": "met" if evidence else "missing", "evidence": evidence}

    must_haves = [skill_result(skill) for skill in required]
    return {
        "job_id": job_id,
        "resume_ref": resume_ref,
        "computed_at": computed_at,
        "must_haves": must_haves,
        "preferred": [skill_result(skill) for skill in sorted(set(requirements) - set(required))],
        "coverage": {"must_have_met": sum(row["status"] == "met" for row in must_haves), "must_have_total": len(must_haves)},
        "resume_checks": checks,
        "resume_check_score": int(score),
        "eligibility": eligibility,
        "provenance": f"rule:fit-v{REPORT_VERSION}",
    }
