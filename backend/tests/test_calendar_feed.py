from datetime import UTC, datetime
from unittest import TestCase

from support import ApiHarness, seed_owned_resources
from models.application_model import Application
from models.job_model import Job


class CalendarTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        self.user = self.h.make_user("calendar@example.test")
        self.h.login_as(self.user)
        self.ids = seed_owned_resources(self.h, self.user)
        job = self.h.db.get(Job, self.ids["job"])
        job.title = "Développeur, Eng;" * 8
        self.h.db.get(Application, self.ids["application"]).deadline = datetime(2026, 12, 11, 23, 30, tzinfo=UTC)
        self.h.db.commit()
        self.prefs = self.h.client.get("/preferences").json()

    def test_ics_valid_and_stable_uids(self):
        url = self.prefs["calendar_path"]
        self.h.logout()
        first = self.h.client.get(url)
        second = self.h.client.get(url)
        self.assertEqual(200, first.status_code)
        self.assertIn(b"BEGIN:VCALENDAR\r\n", first.content)
        self.assertIn(b"DTSTART;VALUE=DATE:20261212", first.content)
        expected = f"UID:deadline-{self.ids['application']}@careerpilot".encode()
        self.assertIn(expected, first.content)
        self.assertIn(expected, second.content)
        self.assertTrue(all(len(line) <= 75 for line in first.content.split(b"\r\n")))

    def test_ics_unknown_token_404(self):
        self.assertEqual(404, self.h.client.get("/calendar/unknown.ics").status_code)

    def test_rotate_invalidates_old_token(self):
        response = self.h.client.post("/calendar/rotate")
        self.assertEqual(200, response.status_code)
        self.assertEqual(404, self.h.client.get(self.prefs["calendar_path"]).status_code)
        self.assertEqual(200, self.h.client.get(response.json()["calendar_path"]).status_code)

    def test_unsubscribe_flips_pref(self):
        from models.user_prefs_model import UserPrefs
        token = self.h.db.get(UserPrefs, self.user.id).unsubscribe_token
        self.h.logout()
        self.assertEqual(200, self.h.client.get(f"/email/unsubscribe/{token}?category=reminders").status_code)
        self.h.login_as(self.user)
        self.assertFalse(self.h.client.get("/preferences").json()["email_reminders"])
