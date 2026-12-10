from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from support import ApiHarness

from routers import resume_router


class ProfileTargetsTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        self.h.login_as(self.h.make_user("profile@example.test"))

    def test_profile_targets_roundtrip(self):
        preferred = {"graduation_year": 2028, "degree": "B.Tech", "target_roles": [" Backend Engineer ", "backend engineer"],
                     "preferred_locations": ["Bengaluru", "Remote"]}
        response = self.h.client.patch("/profile", json=preferred)
        self.assertEqual(200, response.status_code, response.text)
        saved = self.h.client.get("/profile").json()
        self.assertEqual(2028, saved["graduation_year"])
        self.assertEqual("B.Tech", saved["degree"])
        self.assertEqual(["Backend Engineer"], saved["target_roles"])
        self.assertEqual(["Bengaluru", "Remote"], saved["preferred_locations"])
        updated = self.h.client.patch("/profile", json={"preferred_locations": ["Pune"]}).json()
        self.assertEqual("B.Tech", updated["degree"])
        self.assertEqual(["Backend Engineer"], updated["target_roles"])
        self.assertEqual(["Pune"], updated["preferred_locations"])

    def test_graduation_year_bounds(self):
        for year in (2014, 2036):
            response = self.h.client.patch("/profile", json={"graduation_year": year})
            self.assertEqual(422, response.status_code, response.text)
        for field in ("target_roles", "preferred_locations"):
            response = self.h.client.patch("/profile", json={field: [str(i) for i in range(11)]})
            self.assertEqual(422, response.status_code, response.text)

    def test_upload_no_longer_classifies(self):
        with TemporaryDirectory() as folder, patch.object(resume_router, "RESUME_DIR", Path(folder)), patch.object(
            resume_router, "extract_docx_text", return_value="Built Python APIs.",
        ), patch.object(resume_router, "run_career_workflow", create=True) as classifier:
            uploaded = self.h.client.post("/resume/upload", files={"file": ("resume.docx", b"PK fixture")})
            self.assertEqual(200, uploaded.status_code, uploaded.text)
            classifier.assert_not_called()
        self.assertIn("python", uploaded.json()["extracted_skills"])
        self.assertNotIn("career_track_suggestions", uploaded.json())
