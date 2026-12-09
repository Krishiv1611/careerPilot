"""Re-extract stored resumes with the Unicode-preserving cleaner.

Resumes uploaded before 2026-12-09 had every non-ASCII character stripped.
This re-reads each stored file, re-cleans it, and recomputes the parsed
structure and skills. Rows whose file is missing are left unchanged.

Usage (from backend/):  python -m scripts.backfill_resume_text
"""
import logging
from pathlib import Path

from sqlalchemy.orm import Session

from models.resume_model import Resume
from services.docx_resume_service import extract_docx_text
from services.pdf_reader import PDFReader
from services.resume_structure import parse_resume
from services.skill_extractor import SkillExtractor
from services.text_cleaner import TextCleaner


logger = logging.getLogger(__name__)
DEFAULT_RESUME_DIR = Path(__file__).resolve().parents[1] / "data" / "resumes"


def _extract(path: Path, file_type: str) -> str:
    if file_type == "docx":
        return extract_docx_text(path.read_bytes())
    return PDFReader().extract_text(str(path))


def backfill(db: Session, resume_dir: Path = DEFAULT_RESUME_DIR) -> int:
    updated = 0
    extractor = SkillExtractor()
    for resume in db.query(Resume).all():
        path = resume_dir / Path(resume.stored_filename or "").name
        if not resume.stored_filename or not path.is_file():
            logger.warning("Skipping resume %s: stored file is missing", resume.id)
            continue
        try:
            cleaned = TextCleaner.clean_text(_extract(path, resume.file_type or "pdf"))
        except Exception as error:  # one unreadable file must not stop the run
            logger.warning("Skipping resume %s: %s", resume.id, error)
            continue
        if not cleaned.strip():
            continue
        skills, categories = extractor.extract_skills(cleaned)
        resume.raw_text = cleaned
        resume.structure = parse_resume(cleaned)
        resume.extracted_skills = skills
        resume.skill_categories = categories
        updated += 1
    db.commit()
    return updated


def main() -> int:
    from dotenv import load_dotenv

    load_dotenv()
    from models.database import SessionLocal

    logging.basicConfig(level=logging.INFO)
    with SessionLocal() as db:
        count = backfill(db)
    print(f"Re-extracted {count} resume(s).")
    return count


if __name__ == "__main__":
    main()
