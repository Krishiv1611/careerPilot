from datetime import UTC, datetime, timedelta
from unittest import TestCase

from support import ApiHarness
from models.job_model import Job
from services.index_search import search_index


class IndexSearchTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        self.now = datetime.now(UTC)
        self.query = {"role": "Python Intern", "location": "Bangalore", "employment_type": None}

    def job(self, id, title, *, age=0, closed=False):
        self.h.db.add(Job(
            id=id, title=title, company="Example", location="Bengaluru", provider="greenhouse",
            verification_status="verified_ats", description="Build a Python project as an intern.",
            first_seen_at=self.now, posted_at=self.now - timedelta(days=age),
            closed_at=self.now if closed else None,
        ))
        self.h.db.commit()

    def test_search_returns_only_title_matches(self):
        self.job("python", "Python Intern")
        self.job("java", "Java Intern")
        self.assertEqual([job.id for job in search_index(self.h.db, self.query)], ["python"])

    def test_closed_excluded_by_default(self):
        self.job("closed", "Python Intern", closed=True)
        self.assertEqual(search_index(self.h.db, self.query), [])
        self.assertEqual([job.id for job in search_index(self.h.db, self.query, include_closed=True)], ["closed"])

    def test_posted_within_days(self):
        self.job("recent", "Python Intern", age=3)
        self.job("older", "Python Intern", age=8)
        self.assertEqual([job.id for job in search_index(self.h.db, self.query, posted_within_days=7)], ["recent"])
