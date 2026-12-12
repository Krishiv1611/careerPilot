from datetime import UTC, date, datetime
from unittest import TestCase
from uuid import uuid4

from support import ApiHarness
from models.application_model import Application
from models.job_model import Job
from services.application_service import record_event
from services.weekly_review_service import build_review, wilson_interval


class WeeklyReviewTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        self.user = self.h.make_user("review@example.test")
        self.h.login_as(self.user)
        self.week = date(2026, 12, 7)

    def application(self, user=None, applied=None, answer=False):
        user = user or self.user
        job = Job(id=str(uuid4()), title="Backend Intern", company="Example", source="Employer board")
        application = Application(id=str(uuid4()), user_id=user.id, job=job, status="Applied")
        self.h.db.add(application)
        record_event(self.h.db, application, "status_changed", occurred_at=applied or datetime(2026, 12, 8, tzinfo=UTC),
                     from_status="Preparing", to_status="Applied")
        if answer:
            record_event(self.h.db, application, "status_changed", occurred_at=datetime(2026, 12, 10, tzinfo=UTC),
                         from_status="Applied", to_status="Interview")
        self.h.db.commit()
        return application

    def test_rates_hidden_below_min_sample(self):
        self.application(answer=True)
        self.application()
        report = build_review(self.h.db, self.user, self.week)
        self.assertEqual(report["funnel"]["applied"], 2)
        self.assertEqual(report["funnel"]["responses"], 1)
        self.assertIsNone(report["by_source"][0]["rate"])
        self.assertIsNone(report["by_source"][0]["ci"])

    def test_wilson_interval_values(self):
        low, high = wilson_interval(5, 10)
        self.assertAlmostEqual(0.237, low, places=3)
        self.assertAlmostEqual(0.763, high, places=3)

    def test_ghosted_suggestion_after_21_days(self):
        application = self.application(applied=datetime(2026, 11, 15, tzinfo=UTC))
        report = build_review(self.h.db, self.user, self.week, now=datetime(2026, 12, 12, tzinfo=UTC))
        self.assertEqual(report["funnel"]["ghosted"], 1)
        self.assertEqual(self.h.db.get(Application, application.id).status, "Applied")
        self.assertIn("ghosted", " ".join(report["next_week"]).lower())

    def test_review_owner_only(self):
        other = self.h.make_user("private-review@example.test")
        self.application(user=other, answer=True)
        response = self.h.client.get("/review?week=2026-12-07")
        self.assertEqual(200, response.status_code)
        self.assertEqual(response.json()["funnel"]["applied"], 0)
