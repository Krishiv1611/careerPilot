from pathlib import Path
import sys
from unittest import TestCase

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.application_autopsy_service import run_application_autopsy
from services.cover_letter_service import generate_tailored_cover_letter
from services.interview_stress_test_service import generate_resume_defense_matrix
from services.job_reality_service import audit_posting
from services.recruiter_xray_service import analyze_recruiter_xray


class AgentOrchestrationEvalsTests(TestCase):
    """End-to-end system evals across CareerPilot multi-agent orchestration,
    deterministic schema bounds, character limits, and generative coherence."""

    # -------------------------------------------------------------------------
    # 1. Multi-Channel Outreach Character Limits & Structural Integrity
    # -------------------------------------------------------------------------
    def test_multi_channel_outreach_character_constraints_across_payload_extremes(self):
        """Verify strict character boundaries (<200 for alumni, <300 for outreach/LinkedIn)
        and complete email pitch structure across varying lengths of candidate and company names."""
        candidate_names = [
            "Bo",
            "Jane Doe",
            "Alexander Maximillian Montgomery III",
            "Dr. Bartholomew Quintin Fitzwilliam-Smythe The Fourth, Esq.",
        ]
        company_names = [
            "Co",
            "Stripe",
            "International Business Machines Corporation Distributed Systems Division",
            "Super Massive Ultra Global Enterprise Cloud Infrastructure Solutions Incorporated",
        ]

        for candidate in candidate_names:
            for company in company_names:
                pack = generate_tailored_cover_letter(
                    candidate_name=candidate,
                    resume_text="Experienced engineer specializing in Python, FastAPI, Docker, and PostgreSQL.",
                    job_title="Senior Distributed Systems Engineer",
                    company=company,
                    job_description="Seeking distributed systems engineer skilled in Python and Docker.",
                )

                # 1. LinkedIn connection / Outreach Note strictly < 300 chars
                self.assertLess(
                    len(pack["outreach_note_300"]),
                    300,
                    f"Outreach note exceeded 300 chars for candidate='{candidate}', company='{company}' (len={len(pack['outreach_note_300'])})",
                )
                self.assertLess(
                    len(pack["linkedin_connection_note"]),
                    300,
                    f"LinkedIn note exceeded 300 chars for candidate='{candidate}', company='{company}'",
                )

                # 2. Alumni Casual Note strictly < 200 chars
                self.assertLess(
                    len(pack["alumni_casual_note"]),
                    200,
                    f"Alumni note exceeded 200 chars for candidate='{candidate}', company='{company}' (len={len(pack['alumni_casual_note'])})",
                )

                # 3. Cold Email Pitch structure
                self.assertIn("cold_email_pitch", pack)
                pitch = pack["cold_email_pitch"]
                self.assertIsInstance(pitch, dict)
                self.assertIn("subject", pitch)
                self.assertIn("body", pitch)
                self.assertTrue(len(pitch["subject"].strip()) > 0)
                self.assertTrue(len(pitch["body"].strip()) > 0)
                self.assertIn(candidate, pitch["subject"])
                self.assertEqual(candidate, pitch["body"].strip().splitlines()[-1])

                # 4. Screening answers coherence
                self.assertIn("screening_answers", pack)
                self.assertEqual(len(pack["screening_answers"]), 3)
                for qa in pack["screening_answers"]:
                    self.assertTrue(len(qa["question"]) > 0)
                    self.assertTrue(len(qa["answer"]) > 0)

    # -------------------------------------------------------------------------
    # 2. Resume evidence review
    # -------------------------------------------------------------------------
    def test_resume_evidence_review_quotes_claims_without_inventing_assessments(self):
        result = analyze_recruiter_xray(
            "- I am a hardworking team player.\n- Added Python tests covering 15 endpoints.",
            "Requirements: Python and Docker.",
        )
        self.assertEqual(2, len(result["wording_findings"]))
        self.assertTrue(all(item["line_number"] == 1 for item in result["wording_findings"]))
        self.assertEqual(["15 endpoints"], result["measured_bullets"][0]["measures"])
        self.assertEqual(["docker"], result["job_alignment"]["required_gaps"])
        self.assertNotIn("reviewer_personas", result)

    # -------------------------------------------------------------------------
    # 3. Practice questions link to the actual application inputs
    # -------------------------------------------------------------------------
    def test_interview_practice_orders_shared_topics_first(self):
        resume = "Used Docker for local development.\nBuilt internal endpoints with FastAPI."
        posting = "Requirements: FastAPI and PostgreSQL experience."
        results = generate_resume_defense_matrix(resume, posting, company="Stripe")
        questions = results["drill_down_questions"]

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
