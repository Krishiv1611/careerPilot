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

import services.ai_tailoring_service as ai
from config import Settings
from services.ai_tailoring_service import tailor_resume_with_ai, truth_guard_check
from services.llm_client import LLMResult, LLMUnavailable


class AITailoringServiceTests(TestCase):
    def test_truth_guard_passes_truthful_content(self):
        is_safe, reasons = truth_guard_check(
            "Developed API using Python and SQL with 10 endpoints.",
            "Engineered robust API using Python and SQL with 10 endpoints.",
        )
        self.assertTrue(is_safe)
        self.assertEqual([], reasons)

    def test_truth_guard_catches_hallucinated_tools_and_metrics(self):
        is_safe, reasons = truth_guard_check(
            "Developed API using Python.",
            "Developed AWS Kubernetes microservices with 99.9% uptime reducing latency by 45%.",
        )
        self.assertFalse(is_safe)
        self.assertTrue(any("unsupported" in reason.lower() for reason in reasons))

    def test_no_key_raises_unavailable_instead_of_fallback(self):
        with self.assertRaises(LLMUnavailable):
            tailor_resume_with_ai("Built a Python API.", "Rewrite professionally",
                                  settings=Settings(google_api_key=None))

    def test_fabricated_fallback_is_gone(self):
        for name in ("_deterministic_star_tailor", "ACTION_VERB_MAP", "_call_gemini_tailor"):
            self.assertFalse(hasattr(ai, name), name)

    def test_llm_output_is_returned_with_provenance(self):
        fake = LLMResult(data={"content": "Designed a Python API.", "summary": "verbs"},
                         model="m1", input_tokens=1, output_tokens=1)
        with patch("services.ai_tailoring_service.generate_json", return_value=fake) as call:
            result = tailor_resume_with_ai("Built a Python API.", "Stronger verbs", "Python role")
        self.assertEqual("Designed a Python API.", result.content)
        self.assertEqual("llm:m1", result.provenance)
        self.assertIn("resume", call.call_args.kwargs["parts"])
        self.assertIn("instruction", call.call_args.kwargs["parts"])
