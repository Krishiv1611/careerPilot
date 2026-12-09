from pathlib import Path
import sys
from unittest import TestCase

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.recruiter_xray_service import analyze_recruiter_xray


class RecruiterXRayServiceTests(TestCase):
    def test_quotes_current_draft_and_detects_only_explicit_measurements(self):
        resume = (
            "Test Candidate\n"
            "- Worked on Python APIs since 2024.\n"
            "- Added 12 tests and cut latency by 35%.\n"
            "- I am a passionate team player."
        )

        result = analyze_recruiter_xray(resume)

        self.assertEqual(3, result["bullets_count"])
        self.assertEqual([3], [item["line_number"] for item in result["measured_bullets"]])
        self.assertEqual(["12 tests", "35%"], result["measured_bullets"][0]["measures"])
        self.assertEqual(["passionate", "team player"], [item["term"] for item in result["wording_findings"]])
        self.assertIn("passionate team player", result["wording_findings"][0]["excerpt"])
        self.assertNotIn("screen_probability", result)
        self.assertNotIn("remediated_text_preview", result)

    def test_compares_real_mentions_with_target_jd(self):
        result = analyze_recruiter_xray(
            "Projects\n- Built a Python API backed by Postgres.",
            "Requirements: Python, PostgreSQL, Docker",
        )
        alignment = result["job_alignment"]
        self.assertTrue(alignment["has_target"])
        self.assertEqual(["docker"], alignment["required_gaps"])
        self.assertEqual(["postgresql", "python"], [item["skill"] for item in alignment["matched_skills"]])
        self.assertEqual("- Built a Python API backed by Postgres.", alignment["matched_skills"][0]["excerpts"][0])
