from pathlib import Path
import sys
from unittest import TestCase

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.claim_guard import check_claims
from services.resume_structure import parse_resume


SOURCE = parse_resume(
    "Asha Rao\nEDUCATION\nGPA 3.8\nEXPERIENCE\n- Built API with Python at Acme Labs\n- Wrote tests for 12 endpoints"
)


def kinds(flags):
    return sorted({flag["kind"] for flag in flags})


class ClaimGuardTests(TestCase):
    def test_clean_rewrite_has_no_flags(self):
        flags = check_claims(SOURCE, {
            "bullet_id": "s2.b1",
            "rewritten": "Designed and built a Python API at Acme Labs",
            "source_bullet_ids": ["s2.b1"],
        })
        self.assertEqual([], flags)

    def test_number_must_come_from_cited_bullet(self):
        flags = check_claims(SOURCE, {
            "bullet_id": "s2.b1",
            "rewritten": "Built API with Python serving 3.8x traffic",
            "source_bullet_ids": ["s2.b1"],
        })
        self.assertIn("number", kinds(flags))
        self.assertEqual("3.8", [f for f in flags if f["kind"] == "number"][0]["span"])

    def test_numbers_from_another_cited_bullet_are_allowed(self):
        flags = check_claims(SOURCE, {
            "bullet_id": "s2.b1",
            "rewritten": "Built a Python API at Acme Labs with tests for 12 endpoints",
            "source_bullet_ids": ["s2.b1", "s2.b2"],
        })
        self.assertEqual([], flags)

    def test_invented_employer_flagged(self):
        flags = check_claims(SOURCE, {
            "bullet_id": "s2.b1",
            "rewritten": "Led a team at Google building a Python API",
            "source_bullet_ids": ["s2.b1"],
        })
        self.assertIn("entity", kinds(flags))
        self.assertIn("Google", [f["span"] for f in flags])

    def test_new_skill_flagged(self):
        flags = check_claims(SOURCE, {
            "bullet_id": "s2.b1",
            "rewritten": "Built API with Python and Kubernetes at Acme Labs",
            "source_bullet_ids": ["s2.b1"],
        })
        self.assertIn("skill", kinds(flags))

    def test_uncited_proposal_flagged_missing_source(self):
        for ids in ([], ["s9.b9"]):
            with self.subTest(ids=ids):
                flags = check_claims(SOURCE, {"bullet_id": "s2.b1", "rewritten": "Built API",
                                              "source_bullet_ids": ids})
                self.assertIn("missing_source", kinds(flags))
