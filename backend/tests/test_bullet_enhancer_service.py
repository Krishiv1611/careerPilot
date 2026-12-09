from pathlib import Path
import sys
from unittest import TestCase

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.bullet_enhancer_service import enhance_bullet_star


class BulletEnhancerServiceTests(TestCase):
    def test_polishes_a_bullet_without_expanding_candidate_claims(self):
        result = enhance_bullet_star("worked on backend apis using python", "Backend Engineer")
        self.assertEqual("Contributed to backend APIs using Python.", result["enhanced_bullet"])
        self.assertFalse(result["metric_detected"])
        self.assertIn("outcome you observed", result["framework_breakdown"]["result"])
        self.assertEqual("Built a test harness.", enhance_bullet_star("built a test harness")["enhanced_bullet"])

    def test_preserves_existing_quantified_metrics(self):
        bullet = "Reduced database query latency by 42% by adding Redis cache"
        result = enhance_bullet_star(bullet)
        self.assertTrue(result["metric_detected"])
        self.assertIn("42%", result["enhanced_bullet"])
        self.assertIn("Redis", result["enhanced_bullet"])

    def test_handles_empty_or_whitespace_bullet(self):
        result = enhance_bullet_star("")
        self.assertIsInstance(result, dict)
        self.assertEqual(result["original_bullet"], "")
        self.assertIn("enhanced_bullet", result)
