from datetime import UTC, datetime, timedelta
from unittest import TestCase

from sqlalchemy import select

from support import ApiHarness
from ingest.match_saved import match_saved
from models.application_model import Application
from models.job_model import Job
from models.notification_model import Notification
from models.user_job_model import UserJob


class SavedSearchTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        self.user = self.h.make_user("alerts@example.test")
        self.h.login_as(self.user)
        self.now = datetime.now(UTC)

    def save(self, role="Backend Intern"):
        return self.h.client.post("/saved-searches", json={"query": {"role": role}, "alert": True})

    def posting(self, identifier, *, closed=False):
        self.h.db.add(Job(id=identifier, title="Backend Intern", company="Example", provider="lever",
                          first_seen_at=self.now, closed_at=self.now if closed else None))
        self.h.db.flush()

    def test_limit_10_saved_searches(self):
        for number in range(10):
            self.assertEqual(self.save(f"Backend Intern {number}").status_code, 200)
        self.assertEqual(self.save("Different role").status_code, 409)
        self.assertEqual(len(self.h.client.get("/saved-searches").json()["items"]), 10)

    def test_new_matches_notification_once_per_window(self):
        self.assertEqual(self.save().status_code, 200)
        self.posting("new")
        self.h.db.commit()
        start = self.now - timedelta(minutes=5)
        match_saved(self.h.db, start, self.now)
        match_saved(self.h.db, start, self.now)
        self.h.db.commit()
        self.assertEqual([note.kind for note in self.h.db.scalars(select(Notification))], ["new_matches"])

    def test_closed_saved_job_notifies_unless_applied(self):
        self.posting("closed", closed=True)
        self.posting("applied", closed=True)
        for identifier in ("closed", "applied"):
            self.h.db.add(UserJob(id=f"saved-{identifier}", user_id=self.user.id, job_id=identifier, state="saved"))
        self.h.db.add(Application(id="application", user_id=self.user.id, job_id="applied", status="Applied", timeline=[]))
        self.h.db.commit()
        match_saved(self.h.db, self.now - timedelta(minutes=5), self.now)
        self.h.db.commit()
        self.assertEqual([note.kind for note in self.h.db.scalars(select(Notification))], ["saved_job_closed"])
        self.assertIn("closed", self.h.db.scalars(select(Notification.dedupe_key)).one())

    def test_read_marks_only_own(self):
        other = self.h.make_user("another-alerts@example.test")
        self.h.db.add_all([
            Notification(id="mine", user_id=self.user.id, kind="new_matches", title="Mine", body="", link="/jobs", dedupe_key="mine"),
            Notification(id="theirs", user_id=other.id, kind="new_matches", title="Theirs", body="", link="/jobs", dedupe_key="theirs"),
        ])
        self.h.db.commit()
        self.assertEqual(self.h.client.post("/notifications/theirs/read").status_code, 404)
        self.assertEqual(self.h.client.post("/notifications/mine/read").status_code, 200)
        self.assertEqual(self.h.client.get("/notifications?unread=1").json()["unread_count"], 0)
        self.assertIsNone(self.h.db.get(Notification, "theirs").read_at)
