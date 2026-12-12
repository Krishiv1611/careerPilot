from datetime import UTC, datetime, timedelta
import re
from uuid import uuid4

from sqlalchemy import String, func, literal_column, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from ingest.extract import COUNTRIES
from models.candidate_profile_model import CandidateProfile
from models.job_model import Job
from models.job_source_model import JobSource
from models.schemas import JobResponseModel
from models.user_job_model import UserJob
from services.job_discovery_service import SearchQuery
from services.job_reality_service import get_posting_checks
from services.search_matching import location_matches, role_family_allows, title_matches


def search_index(db, q: SearchQuery, *, posted_within_days=None, include_closed=False, limit=50, offset=0,
                 locations=None, employment_types=None, first_seen_since=None) -> list[Job]:
    if limit <= 0:
        return []
    query = select(Job).where(Job.provider.is_not(None))
    if not include_closed:
        query = query.where(Job.closed_at.is_(None))
    if posted_within_days is not None:
        query = query.where(Job.posted_at >= datetime.now(UTC) - timedelta(days=posted_within_days))
    if first_seen_since is not None:
        query = query.where(Job.first_seen_at >= first_seen_since)
    requested_types = employment_types or [q.get("employment_type")]
    type_keys = [re.sub(r"[^a-z]", "", value.casefold()) for value in requested_types if value]
    if type_keys:
        normalized = func.replace(func.replace(func.lower(Job.employment_type), "-", ""), " ", "")
        query = query.where(normalized.in_(type_keys))
    locations = locations or [q.get("location")]

    recency = (func.coalesce(Job.posted_at, Job.first_seen_at).desc().nullslast(), Job.id)
    role = q["role"].strip()
    if not role:
        statements = [query.order_by(*recency)]
    elif db.get_bind().dialect.name == "postgresql":
        vector = literal_column("jobs.search_vector")
        terms = func.plainto_tsquery(literal_column("'english'::regconfig"), role)
        matches = vector.bool_op("@@")(terms)
        statements = [
            query.where(matches).order_by(func.ts_rank_cd(vector, terms).desc(), *recency),
            query.where(~matches).order_by(*recency),
        ]
    else:
        match = func.coalesce(Job.title, "").cast(String) + " " + func.coalesce(Job.description, "").cast(String)
        matched = match.icontains(role, autoescape=True)
        statements = [query.where(matched).order_by(*recency), query.where(~matched).order_by(*recency)]

    jobs = []
    for statement in statements:
        with db.scalars(statement.execution_options(yield_per=100)) as rows:
            for job in rows:
                if not title_matches(role, job.title) or not role_family_allows(role, job.title):
                    continue
                place = {"location": job.location, "is_remote": job.is_remote}
                if not any(location_matches(location, place) for location in locations):
                    continue
                jobs.append(job)
                if len(jobs) >= offset + limit:
                    return jobs[offset:]
    return jobs[offset:]


def eligibility(job_facts, profile) -> dict:
    facts = job_facts if isinstance(job_facts, dict) else {}
    reasons, unknown = [], []
    year = getattr(profile, "graduation_year", None)
    batches = (facts.get("batch_years") or {}).get("values") or []
    minimum = (facts.get("years") or {}).get("min")
    requirement = (facts.get("work_auth") or {}).get("requirement")
    if batches and year is None:
        unknown.append("Graduation year required")
    elif batches and year not in batches:
        reasons.append("Eligible batches: " + ", ".join(map(str, batches)))
    if minimum and minimum > 2:
        if year is None:
            unknown.append(f"Requires at least {minimum} years of experience")
        elif datetime.now(UTC).year - year <= 2:
            reasons.append(f"Requires at least {minimum} years of experience")
    if requirement:
        country = (getattr(profile, "country", None) or "").strip().casefold()
        if not country:
            unknown.append(f"Requires work authorization in {requirement}")
        elif COUNTRIES.get(country, country).casefold() != requirement.casefold():
            reasons.append(f"Requires work authorization in {requirement}")
    if reasons:
        return {"status": "ineligible", "reasons": reasons}
    if unknown:
        return {"status": "unknown", "reasons": unknown}
    if batches:
        return {"status": "eligible", "reasons": [f"Eligible: {year} batch"]}
    if requirement:
        return {"status": "eligible", "reasons": [f"Work authorization in {requirement}"]}
    return {"status": "unknown", "reasons": []}


def candidate_profile(db, user_id):
    return db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user_id))


def index_results(db, user_id, jobs, profile) -> list[dict]:
    """Record jobs displayed to the user without overwriting saved or dismissed states."""
    if not jobs:
        return []
    identifiers = [job.id for job in jobs]
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    db.execute(insert(UserJob).values([{"id": str(uuid4()), "user_id": user_id, "job_id": identifier} for identifier in identifiers])
               .on_conflict_do_nothing(index_elements=[UserJob.user_id, UserJob.job_id]))
    states = dict(db.execute(select(UserJob.job_id, UserJob.state)
                             .where(UserJob.user_id == user_id, UserJob.job_id.in_(identifiers))).all())
    sources: dict[str, list[str]] = {}
    for identifier, source in db.execute(select(JobSource.job_id, JobSource.source).where(JobSource.job_id.in_(identifiers))):
        values = sources.setdefault(identifier, [])
        if source not in values:
            values.append(source)
    return [{
        **JobResponseModel.model_validate(job).model_dump(),
        "job_health": get_posting_checks(job),
        "user_state": states[job.id],
        "eligibility": eligibility(job.facts, profile),
        "sources": sources.get(job.id, [job.provider] if job.provider else []),
    } for job in jobs if states[job.id] != "dismissed"]


def fresh_jobs(db, user, *, days=7, first_seen_since=None, exclude_states=("dismissed",)):
    """Open indexed jobs for the user's target roles that are not ruled out by eligibility."""
    profile = candidate_profile(db, user.id)
    if not profile or not profile.target_roles:
        return profile, {}
    excluded = set(db.scalars(select(UserJob.job_id).where(UserJob.user_id == user.id, UserJob.state.in_(exclude_states))))
    jobs = {}
    for role in profile.target_roles:
        for job in search_index(db, {"role": role}, posted_within_days=days, limit=60, first_seen_since=first_seen_since,
                                locations=profile.preferred_locations, employment_types=profile.employment_types):
            if job.id not in excluded and eligibility(job.facts, profile)["status"] != "ineligible":
                jobs[job.id] = job
    return profile, jobs
