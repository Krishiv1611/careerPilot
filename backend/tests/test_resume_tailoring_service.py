from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))
import os
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("CAREERPILOT_ALLOW_SQLITE_FOR_TESTS", "true")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough")

from config import Settings
from services.llm_client import LLMResult, LLMUnavailable
from services.resume_tailoring_service import (
    analyze_resume_for_job,
    edit_resume_text,
    find_unsupported_claims,
)

NO_KEY = Settings(google_api_key=None, gemini_model=None)


class ResumeTailoringServiceTests(TestCase):
    def test_analysis_separates_supported_and_missing_skills(self):
        analysis = analyze_resume_for_job(
            "Built a Python API with FastAPI and PostgreSQL.",
            "We need Python, FastAPI, and Docker.",
        )
        self.assertEqual(["fastapi", "python"], analysis["matched_skills"])
        self.assertEqual(["docker"], analysis["missing_skills"])

    def test_analysis_never_rewrites_the_resume(self):
        resume = "Asha Rao\nasha@example.com\nEDUCATION\nB.Tech\nPROJECTS\nBuilt a Python API"
        analysis = analyze_resume_for_job(resume, "Python developer")
        self.assertNotIn("tailored_text", analysis)

    def test_truth_guard_rejects_new_technology_and_metrics(self):
        unsupported = find_unsupported_claims(
            "Built a Python API.", "Built a Kubernetes platform that improved speed by 40%."
        )
        self.assertIn("kubernetes", unsupported["skills"])
        self.assertIn("40", unsupported["numbers"])

    def test_prompt_cannot_add_an_unsupported_skill(self):
        with self.assertRaises(ValueError):
            edit_resume_text("Built a Python API", "Built a Python API", "Add Kubernetes to my skills")

    def test_remove_line_is_a_rule(self):
        result = edit_resume_text(
            "Summary\nBuilt a Python API\nUnrelated objective statement",
            "Summary\nBuilt a Python API\nUnrelated objective statement",
            "Remove the unrelated objective statement",
        )
        self.assertEqual("Summary\nBuilt a Python API", result.content)
        self.assertEqual("rule:remove-line", result.provenance)

    def test_move_section_first_keeps_header_on_top(self):
        text = "Asha Rao\nasha@example.com\nEDUCATION\nB.Tech CSE\nPROJECTS\nBuilt a Python API\nShipped a React app"
        result = edit_resume_text(text, text, "Move projects first")
        self.assertEqual(
            "Asha Rao\nasha@example.com\nPROJECTS\nBuilt a Python API\nShipped a React app\nEDUCATION\nB.Tech CSE",
            result.content,
        )
        self.assertEqual("rule:move-section", result.provenance)

    def test_move_unknown_section_is_an_error(self):
        with self.assertRaises(ValueError):
            edit_resume_text("Asha\nEDUCATION\nB.Tech", "Asha\nEDUCATION\nB.Tech", "Move awards first")

    def test_free_form_instruction_without_llm_raises_unavailable(self):
        for instruction in ["Emphasize Python", "Tailor this to the job description",
                            "Rewrite using STAR method", "Shorten it"]:
            with self.subTest(instruction=instruction):
                with self.assertRaises(LLMUnavailable):
                    edit_resume_text("Built a Python API", "Built a Python API", instruction,
                                     settings=NO_KEY)

    def test_llm_edit_returns_llm_provenance(self):
        fake = LLMResult(data={"content": "Designed a Python API", "summary": "verb"},
                         model="m1", input_tokens=1, output_tokens=1)
        with patch("services.ai_tailoring_service.generate_json", return_value=fake):
            result = edit_resume_text("Built a Python API", "Built a Python API", "Make it punchier")
        self.assertEqual("Designed a Python API", result.content)
        self.assertEqual("llm:m1", result.provenance)

    def test_llm_edit_that_invents_claims_is_rejected(self):
        fake = LLMResult(data={"content": "Built a Kubernetes API serving 40k users", "summary": ""},
                         model="m1", input_tokens=1, output_tokens=1)
        with patch("services.ai_tailoring_service.generate_json", return_value=fake):
            with self.assertRaisesRegex(ValueError, "not supported by your resume"):
                edit_resume_text("Built a Python API", "Built a Python API", "Make it punchier")
