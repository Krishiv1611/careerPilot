from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from unittest import TestCase


BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.today_service import application_schedule


class TodayServiceTests(TestCase):
    def test_calendar_schedule_uses_real_dates_and_excludes_closed_applications(self):
        date = datetime(2026, 12, 9, 12)
        entries = application_schedule([
            {"id": "one", "status": "Saved", "job_title": "Intern", "company": "Example",
             "deadline": date + timedelta(days=1), "follow_up_at": date},
            {"id": "two", "status": "Rejected", "deadline": date},
        ])
        self.assertEqual(["one-follow_up_at", "one-deadline"], [item["id"] for item in entries])
        self.assertEqual("Intern at Example", entries[0]["title"])
        self.assertEqual("2026-12-09", entries[0]["date"])


from uuid import uuid4  # noqa: E402

from support import ApiHarness  # noqa: E402
from models.application_event_model import ApplicationEvent  # noqa: E402
from models.application_model import Application  # noqa: E402
from models.job_model import Job  # noqa: E402
from models.resume_model import Resume  # noqa: E402
from models.user_job_model import UserJob  # noqa: E402
from services.today_service import build_queue  # noqa: E402


NOW = datetime(2026, 12, 12, 9, 0, tzinfo=timezone.utc)


def _application(identifier, **fields):
    return {"id": identifier, "status": "Applied", "follow_up_at": None, "deadline": None, "interview_at": None,
            "next_action": None, "job_id": None, "job_title": "Engineer", "company": f"Company {identifier}", **fields}


class TodayQueueTests(TestCase):
    def queue(self, **overrides):
        arguments = {"applications": [], "saved_jobs": [], "fresh_count": 0, "resume_count": 1,
                     "job_count": 3, "draft_version_count": 0, "now": NOW, **overrides}
        return build_queue(**arguments)

    def test_queue_max_three(self):
        applications = [_application(str(day), follow_up_at=NOW - timedelta(days=day)) for day in range(1, 6)]
        queue = self.queue(applications=applications, fresh_count=8, draft_version_count=2)
        self.assertEqual(3, len(queue))
        self.assertEqual(["follow_up"] * 3, [item["kind"] for item in queue])
        self.assertEqual("/applications?application=5", queue[0]["action"]["href"])

    def test_overdue_follow_up_first(self):
        applications = [
            _application("interview", interview_at=NOW + timedelta(days=1)),
            _application("late", follow_up_at=NOW - timedelta(hours=2)),
        ]
        saved = [{"job_id": "j1", "title": "Analyst", "company": "Acme", "days_open": 45}]
        queue = self.queue(applications=applications, saved_jobs=saved, fresh_count=4)
        self.assertEqual(["follow_up", "prepare_interview", "apply"], [item["kind"] for item in queue])
        for item in queue:
            self.assertTrue(item["title"] and item["reason"] and item["action"]["label"] and item["action"]["href"])

    def test_empty_user_gets_onboarding_item(self):
        queue = self.queue(resume_count=0, job_count=0)
        self.assertEqual("onboarding", queue[0]["kind"])
        self.assertEqual("/welcome", queue[0]["action"]["href"])

    def test_fresh_feed_needs_three_new_roles(self):
        self.assertNotIn("review_fresh", [item["kind"] for item in self.queue(fresh_count=2)])
        self.assertEqual("review_fresh", self.queue(fresh_count=3)[0]["kind"])

    def test_closed_terminal_and_far_items_are_ignored(self):
        applications = [
            _application("done", status="Rejected", follow_up_at=NOW - timedelta(days=1)),
            _application("later", interview_at=NOW + timedelta(days=5)),
        ]
        saved = [{"job_id": "young", "title": "Analyst", "company": "Acme", "days_open": 3}]
        kinds = [item["kind"] for item in self.queue(applications=applications, saved_jobs=saved)]
        self.assertNotIn("follow_up", kinds)
        self.assertNotIn("prepare_interview", kinds)
        self.assertNotIn("apply", kinds)

    def test_upcoming_keeps_overdue_and_next_fourteen_days(self):
        entries = application_schedule([
            _application("a", deadline=NOW + timedelta(days=20), follow_up_at=NOW - timedelta(days=3),
                         interview_at=NOW + timedelta(days=2)),
        ], now=NOW)
        self.assertEqual(["a-follow_up_at", "a-interview_at"], [entry["id"] for entry in entries])


class TodayEndpointTests(TestCase):
    def setUp(self):
        self.harness = ApiHarness()
        self.addCleanup(self.harness.close)

    def test_endpoint_uses_owner_records_for_queue_and_review(self):
        db = self.harness.db
        owner, other = self.harness.make_user("owner@example.com"), self.harness.make_user("other@example.com")
        job = Job(id=str(uuid4()), title="Data Analyst", company="Acme", signals={"days_open": 40})
        db.add_all([job, Resume(id=str(uuid4()), user_id=owner.id, raw_text="Python")])
        db.add(UserJob(id=str(uuid4()), user_id=owner.id, job_id=job.id, state="saved"))
        application = Application(id=str(uuid4()), user_id=other.id, status="Applied")
        db.add(application)
        db.flush()
        db.add(ApplicationEvent(application_id=application.id, user_id=other.id, kind="status_changed",
                                from_status="Saved", to_status="Applied",
                                occurred_at=datetime.now(timezone.utc) - timedelta(days=7)))
        db.commit()

        self.harness.login_as(owner)
        body = self.harness.client.get("/today").json()
        self.assertEqual("apply", body["queue"][0]["kind"])
        self.assertEqual(f"/jobs?view=saved&job={job.id}", body["queue"][0]["action"]["href"])
        self.assertEqual({}, body["pipeline"])
        self.assertFalse(body["review_ready"])

        self.harness.login_as(other)
        body = self.harness.client.get("/today").json()
        self.assertEqual({"Applied": 1}, body["pipeline"])
        self.assertTrue(body["review_ready"])
