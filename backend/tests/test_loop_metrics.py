from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, date, datetime
import io
import json
from unittest import TestCase
from uuid import uuid4

from sqlalchemy.orm import sessionmaker

from support import ApiHarness
from models.application_event_model import ApplicationEvent
from models.application_model import Application
from models.user_model import User
from scripts import loop_metrics as loop_metrics_command
from services.application_service import record_event
from services.loop_metrics_service import follow_up_completion, loop_metrics, weekly_active_appliers
from services.weekly_review_service import wilson_interval


WEEK = date(2026, 12, 7)  # Monday; users default to Asia/Kolkata (UTC+5:30)


def at(day, hour=6):
    """A December 2026 moment in UTC; 06:00 UTC is 11:30 the same day in IST."""
    return datetime(2026, 12, day, hour, tzinfo=UTC)


class LoopMetricsTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        self.db = self.h.db
        self.user = self.h.make_user("metrics@example.com")

    def app(self, user=None, status="Applied"):
        application = Application(id=str(uuid4()), user_id=(user or self.user).id, status=status)
        self.db.add(application)
        self.db.flush()
        return application

    def event(self, application, kind, when, **data):
        record_event(self.db, application, kind, occurred_at=when, **data)
        self.db.commit()

    def applied(self, application, when):
        self.event(application, "status_changed", when, from_status="Preparing", to_status="Applied")

    def follow_up(self, application, when, due):
        self.event(application, "follow_up_set", when, date=due.isoformat() if due else None)

    def test_active_appliers_are_distinct_users(self):
        second, earlier = self.h.make_user("second@example.com"), self.h.make_user("earlier@example.com")
        first_app = self.app()
        self.applied(first_app, at(8))
        self.applied(self.app(), at(9))
        self.applied(self.app(second), at(10))
        self.applied(self.app(earlier), at(1))
        self.assertEqual(2, weekly_active_appliers(self.db, date(2026, 12, 9)))

    def test_week_uses_user_timezone(self):
        self.applied(self.app(), datetime(2026, 12, 13, 18, tzinfo=UTC))  # Sunday 23:30 IST
        self.assertEqual(1, weekly_active_appliers(self.db, WEEK))
        self.assertEqual(0, weekly_active_appliers(self.db, date(2026, 12, 14)))

    def test_follow_up_due_and_completed_within_grace(self):
        on_time, late = self.app(), self.app()
        self.follow_up(on_time, at(1), at(8))
        self.event(on_time, "follow_up_done", at(14))
        self.follow_up(late, at(1), at(9))
        self.event(late, "follow_up_done", at(17))
        self.assertEqual({"due": 2, "completed": 1, "rate": None, "ci": None}, follow_up_completion(self.db, WEEK))

    def test_superseded_date_not_due(self):
        application = self.app()
        self.follow_up(application, at(1), at(8))
        self.follow_up(application, at(5), at(20))
        self.assertEqual(0, follow_up_completion(self.db, WEEK)["due"])

    def test_cleared_follow_up_not_due(self):
        application = self.app()
        self.follow_up(application, at(1), at(8))
        self.follow_up(application, at(5), None)
        self.assertEqual(0, follow_up_completion(self.db, WEEK)["due"])

    def test_done_before_due_then_snoozed_counts_completed(self):
        application = self.app()
        self.follow_up(application, at(1), at(8))
        self.event(application, "follow_up_done", at(6))
        self.follow_up(application, at(6, hour=7), at(13))
        self.event(application, "follow_up_done", at(14))
        result = follow_up_completion(self.db, WEEK)
        self.assertEqual((2, 2), (result["due"], result["completed"]))

    def test_one_done_credits_only_the_latest_date(self):
        application = self.app()
        self.follow_up(application, at(1), at(8))
        self.follow_up(application, at(9), at(10))
        self.event(application, "follow_up_done", at(11))
        result = follow_up_completion(self.db, WEEK)
        self.assertEqual((2, 1), (result["due"], result["completed"]))

    def test_terminal_application_excluded(self):
        application = self.app(status="Rejected")
        self.applied(application, at(1))
        self.follow_up(application, at(1), at(9))
        self.event(application, "status_changed", at(8), from_status="Applied", to_status="Rejected")
        self.assertEqual(0, follow_up_completion(self.db, WEEK)["due"])

    def test_rate_and_interval_from_five_due(self):
        for _ in range(5):
            application = self.app()
            self.follow_up(application, at(1), at(8))
            self.event(application, "follow_up_done", at(9))
        result = follow_up_completion(self.db, WEEK)
        self.assertEqual(1.0, result["rate"])
        self.assertEqual(list(wilson_interval(5, 5)), result["ci"])

    def test_loop_metrics_shape(self):
        self.assertEqual({"week": "2026-12-07", "weekly_active_appliers": 0,
                          "follow_ups": {"due": 0, "completed": 0, "rate": None, "ci": None}},
                         loop_metrics(self.db, date(2026, 12, 10)))


class LoopMetricsCommandTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        self.factory = sessionmaker(bind=self.h.engine)

    def run_main(self, argv, today=date(2026, 12, 16)):
        output = io.StringIO()
        with redirect_stdout(output):
            code = loop_metrics_command.main(argv, session_factory=self.factory, today=today)
        return code, output.getvalue()

    def test_default_is_last_complete_week_and_text_output(self):
        code, out = self.run_main([])
        self.assertEqual(0, code)
        self.assertTrue(out.startswith("Week of 2026-12-07: "), out)
        self.assertIn("0 active appliers", out)
        self.assertIn("follow-ups none due", out)

    def test_weeks_json_oldest_first(self):
        code, out = self.run_main(["--weeks", "3", "--json"])
        self.assertEqual(0, code)
        self.assertEqual(["2026-11-23", "2026-11-30", "2026-12-07"], [row["week"] for row in json.loads(out)])

    def test_week_and_weeks_are_exclusive(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.run_main(["--week", "2026-12-07", "--weeks", "2"])

    def test_command_never_writes(self):
        user = self.h.make_user("reader@example.com")
        application = Application(id=str(uuid4()), user_id=user.id, status="Applied")
        self.h.db.add(application)
        record_event(self.h.db, application, "status_changed", occurred_at=at(8), from_status="Preparing", to_status="Applied")
        self.h.db.commit()

        def counts():
            return (self.h.db.query(ApplicationEvent).count(), self.h.db.query(User).count(),
                    self.h.db.query(Application).count())

        before = counts()
        code, out = self.run_main(["--week", "2026-12-09"])
        self.assertEqual(0, code)
        self.assertIn("1 active appliers", out)
        self.assertEqual(before, counts())
