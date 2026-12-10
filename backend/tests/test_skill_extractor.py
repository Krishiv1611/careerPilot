import os
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch


BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.skill_extractor import SkillExtractor


class SkillExtractorTests(TestCase):
    def test_lowercase_go_in_prose_not_a_skill(self):
        skills, _ = SkillExtractor().extract_skills("We go above and beyond to express swift results each spring, reducing rust.")
        self.assertFalse({"go", "express", "swift", "spring", "rust"} & set(skills))

    def test_go_in_skill_list_detected(self):
        extractor = SkillExtractor()
        for text in ("Skills: Python, Go, SQL", "Skills\n- Go\n- Python", "We build services in Go", "Golang experience"):
            with self.subTest(text=text):
                self.assertIn("go", extractor.extract_skills(text)[0])

    def test_c_plus_plus_not_c(self):
        extractor = SkillExtractor()
        skills, _ = extractor.extract_skills("Expertise in C++ and C#")
        self.assertIn("c++", skills)
        self.assertNotIn("c", skills)
        self.assertIn("c", extractor.extract_skills("Skills: C/C++, Python")[0])

    def test_initializes_without_provider_key_for_deterministic_extraction(self):
        with patch.dict(os.environ, {"GOOGLE_API_KEY": ""}):
            extractor = SkillExtractor()

        self.assertIsNone(extractor.embedder)
        self.assertIn("python", extractor.keyword_extract("Built an API with Python and FastAPI"))

    def test_keyword_extraction_uses_token_boundaries(self):
        extractor = SkillExtractor.__new__(SkillExtractor)

        skills = extractor.keyword_extract("Created robust reports for an ongoing project")

        self.assertNotIn("r", skills)
        self.assertNotIn("go", skills)
