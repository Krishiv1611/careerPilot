"""Account data rights: full export and full deletion."""
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
import json
import logging
from pathlib import Path
import zipfile

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session

from models.application_model import Application
from models.application_event_model import ApplicationEvent
from models.application_pack_model import ApplicationPack
from models.auth_token_model import AuthToken
from models.candidate_profile_model import CandidateProfile
from models.github_connection_model import GitHubConnection
from models.github_evidence_model import GitHubEvidence
from models.growth_priority_model import GrowthPriority
from models.job_model import Job
from models.match_model import MatchResult
from models.notification_model import Notification
from models.platform_account_model import PlatformAccount
from models.resume_model import Resume
from models.resume_version_model import ResumeVersion
from models.saved_search_model import SavedSearch
from models.usage_model import UsageEvent
from models.user_job_model import UserJob
from models.user_model import User
from models.user_prefs_model import UserPrefs
from services.github_mcp_service import uninstall_installation
from services.user_job_service import PRIVATE_JOB_SOURCES


logger = logging.getLogger(__name__)
RESUME_DIR = Path(__file__).resolve().parents[1] / "data" / "resumes"

# (archive name, model) in export order.
EXPORT_TABLES = [
    ("resumes", Resume),
    ("resume_versions", ResumeVersion),
    ("candidate_profiles", CandidateProfile),
    ("applications", Application),
    ("application_packs", ApplicationPack),
    ("application_events", ApplicationEvent),
    ("match_results", MatchResult),
    ("github_connections", GitHubConnection),
    ("platform_accounts", PlatformAccount),
    ("github_evidence", GitHubEvidence),
    ("growth_priorities", GrowthPriority),
    ("usage_events", UsageEvent),
    ("saved_searches", SavedSearch),
    ("notifications", Notification),
    ("user_preferences", UserPrefs),
]
HIDDEN_COLUMNS = {"hashed_password", "stored_filename", "token_version", "token_hash", "calendar_token", "unsubscribe_token"}

# Children before parents so foreign keys never block a delete.
DELETE_ORDER = [GitHubEvidence, ApplicationPack, ApplicationEvent, Application, MatchResult, ResumeVersion, Resume, UserJob,
                GrowthPriority, CandidateProfile, PlatformAccount, GitHubConnection, UsageEvent, AuthToken,
                SavedSearch, Notification, UserPrefs]


def _jsonable(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def _row(record) -> dict:
    return {
        column.key: _jsonable(getattr(record, column.key))
        for column in sa_inspect(record).mapper.column_attrs
        if column.key not in HIDDEN_COLUMNS
    }


def _resume_file(resume: Resume) -> Path | None:
    if not resume.stored_filename:
        return None
    path = RESUME_DIR / Path(resume.stored_filename).name
    return path if path.is_file() else None


def export_account(db: Session, user: User) -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("account.json", json.dumps(_row(user), indent=2, ensure_ascii=False))
        for name, model in EXPORT_TABLES:
            rows = db.query(model).filter(model.user_id == user.id).all()
            archive.writestr(f"{name}.json", json.dumps([_row(r) for r in rows], indent=2, ensure_ascii=False))

        saved = (
            db.query(UserJob, Job).join(Job, Job.id == UserJob.job_id)
            .filter(UserJob.user_id == user.id).all()
        )
        archive.writestr("saved_jobs.json", json.dumps(
            [{**_row(user_job), "job": _row(job)} for user_job, job in saved], indent=2, ensure_ascii=False,
        ))

        used_names = set()
        for resume in db.query(Resume).filter(Resume.user_id == user.id).all():
            path = _resume_file(resume)
            if not path:
                continue
            name = Path(resume.original_filename or path.name).name
            if name in used_names:
                name = f"{resume.id}-{name}"
            used_names.add(name)
            archive.write(path, f"files/{name}")
    return buffer.getvalue()


def delete_account(db: Session, user: User) -> None:
    """Delete every row the user owns, their private jobs, and their resume files."""
    files = [path for resume in db.query(Resume).filter(Resume.user_id == user.id).all()
             if (path := _resume_file(resume))]
    private_job_ids = [
        job_id for (job_id,) in db.query(Job.id)
        .join(UserJob, UserJob.job_id == Job.id)
        .filter(UserJob.user_id == user.id, Job.source.in_(PRIVATE_JOB_SOURCES))
        .all()
    ]
    installation = db.query(GitHubConnection).filter(
        GitHubConnection.user_id == user.id, GitHubConnection.oauth_verified_at.is_not(None),
    ).first()
    installation_id = int(installation.installation_id) if installation else None

    for model in DELETE_ORDER:
        db.query(model).filter(model.user_id == user.id).delete(synchronize_session=False)
    for job_id in private_job_ids:
        still_used = (
            db.query(UserJob).filter(UserJob.job_id == job_id).count()
            + db.query(Application).filter(Application.job_id == job_id).count()
            + db.query(ResumeVersion).filter(ResumeVersion.job_id == job_id).count()
        )
        if not still_used:
            db.query(Job).filter(Job.id == job_id).delete(synchronize_session=False)
    db.query(User).filter(User.id == user.id).delete(synchronize_session=False)
    db.commit()

    if installation_id is not None and not uninstall_installation(installation_id):
        logger.warning("GitHub App uninstall failed after account deletion")
    for path in files:
        try:
            path.unlink()
        except OSError:
            logger.warning("Could not delete resume file %s after account deletion", path.name)
