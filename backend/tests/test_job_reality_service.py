from pathlib import Path
import sys
from unittest import TestCase

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.job_reality_service import audit_posting


class JobRealityServiceTests(TestCase):
    def test_audit_has_no_scores(self):
        result = audit_posting({"title": "Developer", "description": "Weekend availability is required."})
        self.assertEqual({"checks"}, set(result))
        weekend = next(check for check in result["checks"] if check["id"] == "weekend_availability")
        self.assertEqual("flag", weekend["status"])
        self.assertEqual("Weekend availability", weekend["evidence"])

    def test_confidential_only_in_company_field_or_title(self):
        posting = {"title": "Backend Engineer", "company": "Example Agency",
                   "description": "Work with confidential documents and build web services."}
        self.assertNotIn("confidential_employer", {check["id"] for check in audit_posting(posting)["checks"]})
        for changes in ({"title": "Engineer (Confidential)"}, {"company": "Confidential Company"}):
            with self.subTest(changes=changes):
                checks = audit_posting({**posting, **changes})["checks"]
                self.assertIn("confidential_employer", {check["id"] for check in checks})

    def test_identifies_benefits_and_mentorship_stated_in_posting(self):
        title = "Junior Backend Engineer"
        jd = """
        We are seeking a junior backend engineer to join our core payments infrastructure team.
        You will be mentored by senior engineers and work on REST APIs and databases.
        Requirements:
        - Python
        - FastAPI or Flask
        - PostgreSQL
        - Git
        Benefits: competitive salary, health insurance, flexible working hours.
        """
        checks = audit_posting({"title": title, "description": jd, "company": "Stripe"})["checks"]
        self.assertEqual({"mentorship", "health_insurance", "flexible_hours"}, {check["id"] for check in checks})
        self.assertTrue(all(check["status"] == "ok" and check["evidence"] for check in checks))

    def test_detects_tech_stack_overload_and_burnout_phrasing(self):
        title = "Fresher Full Stack Web3 Developer"
        jd = """
        Urgent hiring for a fast-paced startup! Candidate must be a rockstar ninja willing to work hard play hard and wear many hats.
        Weekend availability required during crunch times.
        Mandatory skills:
        Python, Java, C++, Rust, Solidity, Flutter, React, Vue, Angular, Kubernetes, Docker, AWS, GCP, Azure, Kafka, Cassandra, GraphQL.
        Stipend: Performance based after 6 months.
        """
        checks = audit_posting({"title": title, "description": jd, "company": "Example Agency"})["checks"]
        flagged_ids = {check["id"] for check in checks if check["status"] == "flag"}
        self.assertTrue({"many_technologies", "weekend_availability", "many_hats"} <= flagged_ids)
        self.assertNotIn("confidential_employer", flagged_ids)

    def test_detects_disguised_sales_or_unpaid_trials(self):
        title = "Junior Software Developer"
        jd = """
        Looking for freshers. Role involves cold calling potential clients to explain our software products, lead generation, and door to door business development.
        100% commission based pay.
        """
        checks = audit_posting({"title": title, "description": jd, "company": "Direct Marketing Corp"})["checks"]
        flagged_ids = {check["id"] for check in checks if check["status"] == "flag"}
        self.assertTrue({"cold_calling", "lead_generation", "commission_pay"} <= flagged_ids)

    def test_missing_description_is_unknown(self):
        result = audit_posting({"title": "Developer", "description": None})
        self.assertEqual([{"id": "description_missing", "status": "unknown", "evidence": None,
                           "label": "Ask for the full posting."}], result["checks"])
