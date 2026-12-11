import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
import sys
from unittest import TestCase, skipUnless
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("CAREERPILOT_ALLOW_SQLITE_FOR_TESTS", "true")

from models.background_job_model import BackgroundJob
from worker.queue import claim_next, enqueue
from worker.registry import task
from worker.run import run_once, tick_schedules


class WorkerQueueTests(TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        BackgroundJob.__table__.create(self.engine)
        self.db = Session(self.engine)
        self.now = datetime(2026, 12, 11, 8, 0, tzinfo=UTC)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.db.close)
        registry = patch.dict("worker.registry.tasks", clear=True)
        registry.start()
        self.addCleanup(registry.stop)

    def test_enqueue_dedupes(self):
        first = enqueue(self.db, "example", {"a": 1}, run_at=self.now, dedupe_key="example:1")
        self.db.commit()
        again = enqueue(self.db, "example", {"a": 2}, run_at=self.now, dedupe_key="example:1")
        self.assertEqual(again.id, first.id)
        self.assertEqual(again.payload, {"a": 1})
        self.assertEqual(len(self.db.scalars(select(BackgroundJob)).all()), 1)

    def test_run_once_executes_and_marks_done(self):
        seen = []

        @task("example")
        def _handler(_db, payload):
            seen.append(payload)

        job = enqueue(self.db, "example", {"a": 1}, run_at=self.now)
        future = enqueue(self.db, "example", {"a": 2}, run_at=self.now + timedelta(minutes=1))
        self.db.commit()
        self.assertEqual(run_once(self.db, self.now), 1)
        self.assertEqual(seen, [{"a": 1}])
        self.assertEqual(job.status, "done")
        self.assertEqual(job.attempts, 1)
        self.assertEqual(future.status, "queued")
        self.assertEqual(run_once(self.db, self.now), 0)

    def test_failure_retries_with_backoff_then_fails(self):
        @task("failing")
        def _handler(db, _payload):
            enqueue(db, "orphan", {}, run_at=self.now)
            raise ValueError("handler error")

        job = enqueue(self.db, "failing", {}, run_at=self.now)
        self.db.commit()
        current = self.now
        for attempt in range(1, 6):
            self.assertEqual(run_once(self.db, current), 1)
            self.assertEqual(job.attempts, attempt)
            self.assertIsNone(self.db.scalar(select(BackgroundJob).where(BackgroundJob.kind == "orphan")))
            if attempt < 5:
                self.assertEqual(job.status, "queued")
                self.assertEqual(run_once(self.db, current), 0)
                current += timedelta(minutes=2**attempt)
                self.assertEqual(job.run_at.replace(tzinfo=UTC), current)
        self.assertEqual(job.status, "failed")
        self.assertIn("handler error", job.last_error)

    def test_tick_schedules_is_idempotent_within_period(self):
        task("interval", schedule="every:6h")(lambda _db, _payload: None)
        task("daily", schedule="daily:07:30")(lambda _db, _payload: None)
        task("weekly", schedule="weekly:sun:18:00")(lambda _db, _payload: None)
        self.assertEqual(tick_schedules(self.db, self.now), 3)
        self.db.commit()
        self.assertEqual(run_once(self.db, self.now), 3)
        self.assertEqual(tick_schedules(self.db, self.now + timedelta(minutes=1)), 0)
        self.assertEqual(tick_schedules(self.db, self.now + timedelta(hours=4)), 1)
        keys = self.db.scalars(select(BackgroundJob.dedupe_key)).all()
        self.assertCountEqual(keys, [
            "interval:2026-12-11T06:00:00+00:00",
            "interval:2026-12-11T12:00:00+00:00",
            "daily:2026-12-11T07:30:00+00:00",
            "weekly:2026-12-06T18:00:00+00:00",
        ])


@skipUnless(os.environ.get("CAREERPILOT_VERIFY_POSTGRES") == "1", "requires an isolated migrated PostgreSQL database")
class PostgresWorkerClaimTests(TestCase):
    def test_claim_skips_locked_row_and_rollback_releases_it(self):
        engine = create_engine(os.environ["DATABASE_URL"])
        self.addCleanup(engine.dispose)
        job_ids = []
        now = datetime.now(UTC)
        try:
            with Session(engine) as setup:
                for offset in (2, 1):
                    job = enqueue(setup, "test", {}, run_at=now - timedelta(seconds=offset), dedupe_key=uuid4().hex)
                    job_ids.append(job.id)
                setup.commit()

            with Session(engine) as first, Session(engine) as second:
                self.assertEqual(claim_next(first, now).id, job_ids[0])
                self.assertEqual(claim_next(second, now).id, job_ids[1])
                first.rollback()
                self.assertEqual(claim_next(second, now).id, job_ids[0])
        finally:
            with engine.begin() as connection:
                connection.execute(delete(BackgroundJob).where(BackgroundJob.id.in_(job_ids)))
