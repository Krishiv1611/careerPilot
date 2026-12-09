from pathlib import Path
import sys
from unittest import TestCase

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.application_autopsy_service import run_application_autopsy
from services.cover_letter_service import generate_tailored_cover_letter
from services.interview_stress_test_service import generate_resume_defense_matrix
from services.job_reality_service import audit_job_reality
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
    # 5. Job Reality Audit Score Boundedness, Detected Tech & Safety Warnings
    # -------------------------------------------------------------------------
    def test_job_reality_audit_boundedness_tech_count_and_warnings(self):
        """Verify role health score boundedness (0-100), detected_tech_count,
        and ghost job / burnout / disguised role warning detection."""
        allowed_verdicts = {"High Quality", "Proceed with Caution", "High-Risk Post"}

        # 1. Normal Healthy Role
        healthy_res = audit_job_reality(
            title="Junior Software Engineer",
            description=(
                "Join Stripe's engineering team as a Junior Software Engineer. We provide structured mentorship "
                "by senior engineers to help you grow. In this role, you will build and maintain backend services "
                "using Python and FastAPI. We offer comprehensive health insurance, learning budget, flexible hours, "
                "and an inclusive engineering culture with standard 40-hour work weeks."
            ),
            company="Stripe",
        )
        self.assertGreaterEqual(healthy_res["role_health_score"], 0)
        self.assertLessEqual(healthy_res["role_health_score"], 100)
        self.assertEqual("High Quality", healthy_res["health_verdict"])
        self.assertIsInstance(healthy_res["detected_tech_count"], int)
        self.assertGreaterEqual(healthy_res["detected_tech_count"], 1)
        self.assertEqual("Low", healthy_res["ghost_job_risk"])

        # 2. Limited posting details and employer visibility
        ghost_res = audit_job_reality(
            title="Developer",
            description="Confidential agency looking for talent.",
            company="Confidential",
        )
        self.assertGreaterEqual(ghost_res["role_health_score"], 0)
        self.assertLessEqual(ghost_res["role_health_score"], 100)
        self.assertIn(ghost_res["health_verdict"], allowed_verdicts)
        self.assertEqual("High", ghost_res["ghost_job_risk"])
        posting_details = " ".join(ghost_res["red_flags"])
        self.assertIn("under 35 words", posting_details)
        self.assertIn("Confirm who is hiring", posting_details)

        # 3. Burnout Culture & Toxic Patterns
        burnout_res = audit_job_reality(
            title="Rockstar Developer",
            description=(
                "Fast-paced environment! We work hard, play hard and wear many hats. "
                "Weekend availability and 24/7 support required during urgent hiring crunch time."
            ),
            company="Chaos Corp",
        )
        self.assertGreaterEqual(burnout_res["role_health_score"], 0)
        self.assertLessEqual(burnout_res["role_health_score"], 100)
        self.assertEqual("High-Risk Post", burnout_res["health_verdict"])
        # Should flag burnout phrases
        red_flags_str = " ".join(burnout_res["red_flags"]).lower()
        self.assertIn("work hard, play hard", red_flags_str)
        self.assertIn("wear many hats", red_flags_str)
        self.assertIn("weekend availability", red_flags_str)

        # 4. Disguised Non-Engineering Role
        disguised_res = audit_job_reality(
            title="Tech Trainee",
            description="Lead generation and telecalling clients with 100% commission compensation.",
            company="Sales Hub",
        )
        self.assertEqual("High-Risk Post", disguised_res["health_verdict"])
        flags_str = " ".join(disguised_res["red_flags"]).lower()
        self.assertTrue("commission" in flags_str or "telecalling" in flags_str)

        # 5. Junior Tech Stack Overload
        overload_res = audit_job_reality(
            title="Junior Software Engineer",
            description=(
                "Entry level graduate role: Must know Python, Java, C++, Go, Rust, React, Angular, Vue, "
                "FastAPI, Docker, Kubernetes, AWS, GCP, Azure, PostgreSQL, Redis, Kafka, and GraphQL."
            ),
            company="Overload Inc",
        )
        self.assertGreaterEqual(overload_res["detected_tech_count"], 10)
        overload_flags = " ".join(overload_res["red_flags"]).lower()
        self.assertIn("technologies", overload_flags)
        self.assertIn("which ones are required", overload_flags)
