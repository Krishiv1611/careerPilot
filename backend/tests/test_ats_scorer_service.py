from pathlib import Path
import sys
from unittest import TestCase

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.ats_scorer_service import evaluate_resume_checks


class ATSScorerServiceTests(TestCase):
    def test_full_resume_passes_resume_checks(self):
        resume = """John Doe
john@example.com | 555-123-4567 | github.com/johndoe | linkedin.com/in/johndoe

TECHNICAL SKILLS
Languages: Python, SQL
Frameworks: FastAPI, React

EXPERIENCE
Software Engineering Intern, Acme Corp
- Engineered REST APIs using Python and FastAPI, increasing throughput by 35%.
- Optimized database queries in PostgreSQL, reducing query latency by 50ms across 10000 records.

EDUCATION
Bachelor of Science in Computer Science, State University, 2024
"""
        result = evaluate_resume_checks(resume, required_skills=["python", "fastapi", "sql"], missing_required=[])
        self.assertEqual(100, result["resume_check_score"])
        self.assertTrue(all(item["passed"] for item in result["resume_checks"]))

    def test_penalizes_missing_must_haves_and_passive_bullets(self):
        resume = """John Doe
john@example.com

EXPERIENCE
- Worked on some stuff and helped with backend tasks.
"""
        missing = ["python", "docker", "kubernetes", "aws", "postgresql"]
        result = evaluate_resume_checks(resume, required_skills=missing, missing_required=missing)
        checks = {item["id"]: item for item in result["resume_checks"]}
        self.assertFalse(checks["required_skills"]["passed"])
        self.assertIn("docker", checks["required_skills"]["detail"])
        self.assertFalse(checks["action_verbs"]["passed"])

    def test_empty_resume_handling(self):
        result = evaluate_resume_checks("", required_skills=[], missing_required=[])
        self.assertEqual(result["resume_check_score"], 0)
        self.assertFalse(any(item["passed"] for item in result["resume_checks"]))
