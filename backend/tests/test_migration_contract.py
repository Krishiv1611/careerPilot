import os
from datetime import datetime
from pathlib import Path
import sys
import tempfile
from unittest import TestCase, skipUnless

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import MetaData, Table, create_engine, select, text
from sqlalchemy.engine import make_url


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("CAREERPILOT_ALLOW_SQLITE_FOR_TESTS", "true")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough")


def _alembic_config() -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    config.set_main_option("prepend_sys_path", str(BACKEND_ROOT))
    return config


def _upgrade(database_url: str, revision: str = "head") -> None:
    previous = {
        key: os.environ.get(key)
        for key in ("DATABASE_URL", "CAREERPILOT_ALLOW_SQLITE_FOR_TESTS")
    }
    os.environ["DATABASE_URL"] = database_url
    os.environ["CAREERPILOT_ALLOW_SQLITE_FOR_TESTS"] = "true"
    try:
        command.upgrade(_alembic_config(), revision)
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


class MigrationContractTests(TestCase):
    def test_migrated_schema_matches_models_exactly(self):
        import models  # noqa: F401  registers every table on Base.metadata
        from models.database import Base

        with tempfile.TemporaryDirectory() as temp_dir:
            database_url = f"sqlite:///{(Path(temp_dir) / 'careerpilot.db').as_posix()}"
            _upgrade(database_url)
            engine = create_engine(database_url)
            try:
                with engine.connect() as connection:
                    diff = compare_metadata(
                        MigrationContext.configure(connection), Base.metadata
                    )
            finally:
                engine.dispose()

        self.assertEqual(diff, [], f"Model/migration drift: {diff}")

    @skipUnless(os.environ.get("CAREERPILOT_VERIFY_POSTGRES") == "1", "requires a migrated PostgreSQL database")
    def test_postgres_schema_matches_models_exactly(self):
        from migrations.search_index_metadata import include_orm_object
        from models.database import Base

        database_url = make_url(os.environ["DATABASE_URL"])
        self.assertEqual(database_url.get_backend_name(), "postgresql")
        engine = create_engine(database_url)
        try:
            with engine.connect() as connection:
                context = MigrationContext.configure(connection, opts={"include_object": include_orm_object})
                expected_heads = ScriptDirectory.from_config(_alembic_config()).get_heads()
                self.assertCountEqual(context.get_current_heads(), expected_heads)
                diff = compare_metadata(context, Base.metadata)
                index_definition = connection.scalar(text(
                    "SELECT indexdef FROM pg_indexes WHERE tablename='jobs' AND indexname='ix_jobs_search_vector'"
                ))
                self.assertIn("USING gin (search_vector)", index_definition)
                with connection.begin_nested():
                    connection.execute(text("""
                        INSERT INTO jobs (id, title, company, description, verification_status)
                        VALUES ('fts-contract-check', 'Backend Engineer', 'Test', 'Build APIs', 'verified_ats')
                    """))
                    self.assertTrue(connection.scalar(text("""
                        SELECT search_vector @@ plainto_tsquery('english', 'backend engineer')
                        FROM jobs WHERE id='fts-contract-check'
                    """)))
        finally:
            engine.dispose()

        self.assertEqual(diff, [], f"PostgreSQL model/migration drift: {diff}")

    def test_fit_report_migration_preserves_previous_match_attempts(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_url = f"sqlite:///{(Path(temp_dir) / 'careerpilot.db').as_posix()}"
            _upgrade(database_url, "20261209_05a")
            engine = create_engine(database_url)
            try:
                metadata = MetaData()
                users = Table("users", metadata, autoload_with=engine)
                resumes = Table("resumes", metadata, autoload_with=engine)
                jobs = Table("jobs", metadata, autoload_with=engine)
                matches = Table("match_results", metadata, autoload_with=engine)
                with engine.begin() as conn:
                    conn.execute(users.insert().values(id=1, email="owner@example.test", hashed_password="unused"))
                    conn.execute(resumes.insert().values(id="resume", user_id=1, raw_text="Python"))
                    conn.execute(jobs.insert().values(id="job", title="Developer", company="Example"))
                    for day, score in ((1, 10.0), (2, 20.0)):
                        conn.execute(matches.insert().values(
                            id=f"attempt-{day}", user_id=1, resume_id="resume", job_id="job", eligible=True,
                            eligibility_status="eligible", eligibility_reasons=[], coverage_percent=100, requirements=[],
                            matched_skills=[], missing_skills=[], must_have_skills=[], missing_must_haves=[], evidence_map={},
                            ats_score=score, created_at=datetime(2026, 12, day),
                        ))

                _upgrade(database_url)
                metadata = MetaData()
                matches = Table("match_results", metadata, autoload_with=engine)
                users = Table("users", metadata, autoload_with=engine)
                with engine.connect() as conn:
                    rows = conn.execute(select(
                        matches.c.id, matches.c.resume_version_key, matches.c.resume_check_score, matches.c.report_version,
                    ).order_by(matches.c.id)).all()
                    session_subject = conn.scalar(select(users.c.session_subject).where(users.c.id == 1))
            finally:
                engine.dispose()

        self.assertEqual([("attempt-1", "legacy:attempt-1", 10.0, 0), ("attempt-2", "resume:resume", 20.0, 0)], rows)
        self.assertEqual(32, len(session_subject))
