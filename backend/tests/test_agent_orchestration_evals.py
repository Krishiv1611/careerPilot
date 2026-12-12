from pathlib import Path
import sys
from unittest import TestCase

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.application_autopsy_service import run_application_autopsy
from services.interview_stress_test_service import generate_resume_defense_matrix
from services.job_reality_service import audit_posting


class AgentOrchestrationEvalsTests(TestCase):
    """End-to-end system evals across CareerPilot multi-agent orchestration,
    deterministic schema bounds, character limits, and generative coherence."""

    # -------------------------------------------------------------------------
    # 3. Practice questions link to the actual application inputs
    # -------------------------------------------------------------------------
    def test_interview_practice_orders_shared_topics_first(self):
        resume = "Used Docker for local development.\nBuilt internal endpoints with FastAPI."
        posting = "Requirements: FastAPI and PostgreSQL experience."
        results = generate_resume_defense_matrix(resume, posting, company="Stripe")
        questions = results["topics"]

        self.assertEqual(["apis", "containers", "databases"], [item["topic"] for item in questions])
        self.assertIn(questions[0]["resume_excerpt"], resume)
        self.assertIn(questions[0]["job_excerpt"], posting)
        self.assertIsNone(questions[2]["resume_excerpt"])

    # -------------------------------------------------------------------------
    # 4. Review distinguishes candidate notes from the employer's outcome
    # -------------------------------------------------------------------------
    def test_closed_application_review_does_not_infer_an_employer_decision(self):
        review = run_application_autopsy(
            "Built React interfaces",
            "Requirements:\n- Docker experience",
            application_notes="I emailed about feedback.",
            status="Rejected",
        )

        self.assertEqual("post_mortem", review["mode"])
        self.assertEqual("I emailed about feedback.", review["application_notes"])
        self.assertIn("no confirmed reason", review["outcome_summary"])
        self.assertEqual("docker", review["gaps"][0]["skill"])
        self.assertEqual("/growth?skill=docker", review["gaps"][0]["blueprint"]["url"])

    # -------------------------------------------------------------------------
    # 5. Posting checklist evidence across high-variance descriptions
    # -------------------------------------------------------------------------
    def test_posting_checklist_reports_evidence_for_each_check(self):
        cases = [
            ("Junior Software Engineer", "Stripe", (
                "Join Stripe's engineering team as a Junior Software Engineer. We provide structured mentorship "
                "by senior engineers to help you grow. In this role, you will build and maintain backend services "
                "using Python and FastAPI. We offer comprehensive health insurance, learning budget, flexible hours, "
                "and an inclusive engineering culture with standard 40-hour work weeks."
            ), "ok", {"mentorship", "health_insurance", "learning_support", "flexible_hours"}),
            ("Developer", "Confidential", "Confidential agency looking for talent.",
             "flag", {"description_short", "confidential_employer"}),
            ("Rockstar Developer", "Chaos Corp", (
                "Fast-paced environment! We work hard, play hard and wear many hats. "
                "Weekend availability and 24/7 support required during urgent hiring crunch time."
            ), "flag", {"work_hard_play_hard", "many_hats", "weekend_availability"}),
            ("Tech Trainee", "Sales Hub", "Lead generation and telecalling clients with 100% commission compensation.",
             "flag", {"lead_generation", "cold_calling", "commission_pay"}),
            ("Junior Software Engineer", "Overload Inc", (
                "Entry level graduate role: Must know Python, Java, C++, Go, Rust, React, Angular, Vue, "
                "FastAPI, Docker, Kubernetes, AWS, GCP, Azure, PostgreSQL, Redis, Kafka, and GraphQL."
            ), "flag", {"many_technologies"}),
        ]
        for title, company, description, status, expected in cases:
            with self.subTest(company=company):
                audit = audit_posting({"title": title, "description": description, "company": company})
                self.assertEqual({"checks"}, set(audit))
                matching = {item["id"]: item["evidence"] for item in audit["checks"] if item["status"] == status}
                self.assertTrue(expected <= matching.keys())
                self.assertTrue(all(matching[check] for check in expected))
