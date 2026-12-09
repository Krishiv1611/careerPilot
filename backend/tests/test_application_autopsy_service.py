from pathlib import Path
import sys
from unittest import TestCase

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.application_autopsy_service import run_application_autopsy


class ApplicationReviewServiceTests(TestCase):
    def test_gaps_prioritize_requirements_and_link_only_real_blueprints(self):
        posting = "Minimum qualifications:\n- Docker and Python\nPreferred:\n- Kubernetes"
        review = run_application_autopsy("Used Git to collaborate across projects.", posting, status="Applied")

        self.assertEqual("pre_mortem", review["mode"])
        self.assertEqual(["docker", "python", "kubernetes"], [gap["skill"] for gap in review["gaps"]])
        self.assertEqual([True, True, False], [gap["required"] for gap in review["gaps"]])
        self.assertIn(review["gaps"][0]["posting_excerpt"], posting)
        self.assertEqual("/growth?skill=docker", review["gaps"][0]["blueprint"]["url"])
        self.assertIsNone(review["gaps"][1]["blueprint"])
        self.assertIsNone(review["outcome_summary"])

    def test_no_gap_is_invented_for_an_incomplete_comparison(self):
        review = run_application_autopsy(" ", "Docker required.", status="Rejected")
        self.assertEqual([], review["gaps"])
        self.assertIn("are needed", review["summary"])
        self.assertIn("no confirmed reason", review["outcome_summary"])

    def test_no_gap_is_invented_when_resume_matches_recognized_skills(self):
        review = run_application_autopsy("Wrote Python", "Python", status="Withdrawn")
        self.assertEqual([], review["gaps"])
        self.assertIn("Every recognized skill", review["summary"])
        self.assertEqual("Marked withdrawn.", review["outcome_summary"])
