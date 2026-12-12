from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sqlalchemy import MetaData, Table, create_engine, select

from support import ApiHarness, seed_owned_resources
from test_migration_contract import _upgrade


class ApplicationEventsTests(TestCase):
    def test_backfill_preserves_order_and_count(self):
        with TemporaryDirectory() as directory:
            url = "sqlite:///" + (Path(directory) / "events.db").as_posix()
            _upgrade(url, "20261210_07")
            engine = create_engine(url)
            try:
                with engine.begin() as conn:
                    users = Table("users", MetaData(), autoload_with=conn)
                    applications = Table("applications", MetaData(), autoload_with=conn)
                    conn.execute(users.insert().values(
                        id=1, email="legacy@example.test", hashed_password="unused", session_subject="legacy",
                    ))
                    conn.execute(applications.insert().values(
                        id="legacy", user_id=1, status="Applied", status_source="user", timeline=[
                            {"status": "Saved", "created_at": "2026-12-01T00:00:00Z"},
                            {"status": "Preparing", "created_at": "2026-12-01T00:00:00Z"},
                            {"event": "resume_linked", "status": "Preparing", "resume_version_id": "old"},
                            {"status": "Applied", "created_at": "2026-12-02T00:00:00Z"},
                        ],
                    ))
                _upgrade(url)
                with engine.connect() as conn:
                    events = Table("application_events", MetaData(), autoload_with=conn)
                    rows = conn.execute(select(events).order_by(events.c.id)).mappings().all()
                    self.assertEqual([row["kind"] for row in rows], ["status_changed", "status_changed", "resume_linked", "status_changed"])
                    self.assertEqual(rows[2]["data"]["resume_version_id"], "old")
                    self.assertEqual(rows[-1]["from_status"], "Preparing")
                    self.assertNotIn("timeline", Table("applications", MetaData(), autoload_with=conn).c)
            finally:
                engine.dispose()

    def test_status_change_writes_event(self):
        h = ApiHarness()
        self.addCleanup(h.close)
        user = h.make_user("events@example.test")
        identifier = seed_owned_resources(h, user)["application"]
        h.login_as(user)
        self.assertEqual(200, h.client.patch(f"/applications/{identifier}/status", json={"status": "Preparing"}).status_code)
        response = h.client.get(f"/applications/{identifier}/events")
        self.assertEqual(200, response.status_code)
        event = response.json()["items"][-1]
        self.assertEqual((event["kind"], event["from_status"], event["to_status"]), ("status_changed", "Saved", "Preparing"))

    def test_events_owner_only(self):
        h = ApiHarness()
        self.addCleanup(h.close)
        owner = h.make_user("owner-events@example.test")
        identifier = seed_owned_resources(h, owner)["application"]
        h.login_as(h.make_user("other-events@example.test"))
        self.assertEqual(404, h.client.get(f"/applications/{identifier}/events").status_code)
