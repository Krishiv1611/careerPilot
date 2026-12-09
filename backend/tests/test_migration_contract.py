import os
from pathlib import Path
import sys
import tempfile
from unittest import TestCase

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("CAREERPILOT_ALLOW_SQLITE_FOR_TESTS", "true")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough")


def _upgrade_to_head(database_url: str) -> None:
    previous = {
        key: os.environ.get(key)
        for key in ("DATABASE_URL", "CAREERPILOT_ALLOW_SQLITE_FOR_TESTS")
    }
    os.environ["DATABASE_URL"] = database_url
    os.environ["CAREERPILOT_ALLOW_SQLITE_FOR_TESTS"] = "true"
    try:
        config = Config(str(PROJECT_ROOT / "alembic.ini"))
        config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
        config.set_main_option("prepend_sys_path", str(BACKEND_ROOT))
        command.upgrade(config, "head")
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
            _upgrade_to_head(database_url)
            engine = create_engine(database_url)
            try:
                with engine.connect() as connection:
                    diff = compare_metadata(
                        MigrationContext.configure(connection), Base.metadata
                    )
            finally:
                engine.dispose()

        self.assertEqual(diff, [], f"Model/migration drift: {diff}")
