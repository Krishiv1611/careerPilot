"""Convert job descriptions stored as escaped HTML ("&lt;p&gt;...") into text.

Greenhouse postings fetched before 2026-12-09 were stored without unescaping.
Usage (from backend/):  python -m scripts.repair_job_descriptions
"""
from sqlalchemy.orm import Session

from models.job_model import Job
from services.html_text import html_to_text


def repair(db: Session) -> int:
    fixed = 0
    for job in db.query(Job).filter(Job.description.like("%&lt;%")).all():
        job.description = html_to_text(job.description)
        job.job_health = None
        fixed += 1
    db.commit()
    return fixed


def main() -> int:
    from dotenv import load_dotenv

    load_dotenv()
    from models.database import SessionLocal

    with SessionLocal() as db:
        count = repair(db)
    print(f"Repaired {count} job description(s).")
    return count


if __name__ == "__main__":
    main()
