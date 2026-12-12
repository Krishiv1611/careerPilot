from datetime import UTC, datetime
from unittest import TestCase
from unittest.mock import patch

from support import ApiHarness, seed_owned_resources
from models.application_model import Application
from services.reminder_service import due_items, schedule_reminders
from worker.run import run_once


class ReminderTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        self.user = self.h.make_user("reminder@example.test")
        self.h.login_as(self.user)
        self.identifier = seed_owned_resources(self.h, self.user)["application"]
        self.now = datetime(2026, 12, 12, 2, tzinfo=UTC)
        self.application = self.h.db.get(Application, self.identifier)
        self.application.follow_up_at = datetime(2026, 12, 11, 23, 30, tzinfo=UTC)
        self.h.db.commit()

    def test_due_today_uses_user_timezone(self):
        item = due_items(self.h.db, self.user, self.now.date())[0]
        self.assertEqual(item["date"], "2026-12-12")
        self.assertFalse(item["overdue"])

    def test_one_email_per_user_per_day(self):
        self.user.email_verified_at = self.now
        self.h.db.commit()
        with patch("services.reminder_service.send") as send:
            for _ in range(2):
                schedule_reminders(self.h.db, self.now)
                self.h.db.commit()
                run_once(self.h.db, self.now)
        send.assert_called_once()
        self.assertIn("category=reminders", send.call_args.args[2])

    def test_unverified_users_get_no_email(self):
        with patch("services.reminder_service.send") as send:
            schedule_reminders(self.h.db, self.now)
            self.h.db.commit()
            run_once(self.h.db, self.now)
        send.assert_not_called()

    def test_complete_follow_up_snoozes(self):
        response = self.h.client.post(f"/applications/{self.identifier}/follow-up/complete", json={"snooze_days": 7})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIsNotNone(response.json()["follow_up_at"])
        response = self.h.client.post(f"/applications/{self.identifier}/follow-up/complete", json={"snooze_days": 0})
        self.assertIsNone(response.json()["follow_up_at"])
        items = self.h.client.get(f"/applications/{self.identifier}/events").json()["items"]
        self.assertEqual([event["kind"] for event in items].count("follow_up_done"), 2)
