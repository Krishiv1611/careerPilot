from pathlib import Path
import sys
from unittest import TestCase
import httpx

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.leetcode_service import fetch_leetcode_stats
from services.github_public_service import format_github_bullet
from services.linkedin_pdf_service import parse_linkedin_text_profile


class PlatformConnectorsTests(TestCase):
    def test_leetcode_counts_difficulty_without_inventing_an_acceptance_rate(self):
        profile = {"data": {"matchedUser": {
            "username": "coderboy",
            "profile": {"ranking": 45000},
            "submitStats": {"acSubmissionNum": [
                {"difficulty": "All", "count": 150}, {"difficulty": "Easy", "count": 60},
                {"difficulty": "Medium", "count": 75}, {"difficulty": "Hard", "count": 15},
            ]},
        }}}
        transport = httpx.MockTransport(lambda _: httpx.Response(200, json=profile))
        result = fetch_leetcode_stats("coderboy", transport=transport)
        self.assertEqual("ok", result["status"])
        stats = result["data"]
        self.assertEqual("coderboy", stats["username"])
        self.assertEqual(150, stats["total_solved"])
        self.assertEqual(75, stats["medium_solved"])
        self.assertEqual(45000, stats["ranking"])
        self.assertNotIn("acceptance_rate", stats)

    def test_leetcode_graphql_failure_and_missing_user_are_distinct(self):
        for payload, status in (
            ({"data": {"matchedUser": None}}, "not_found"),
            ({"errors": [{"message": "Internal error"}]}, "upstream_error"),
        ):
            with self.subTest(status=status):
                transport = httpx.MockTransport(lambda _: httpx.Response(200, json=payload))
                self.assertEqual(status, fetch_leetcode_stats("sample", transport=transport)["status"])

    def test_github_bullet_uses_only_the_sample_for_stars_and_languages(self):
        bullet = format_github_bullet({"public_repos": 12, "sample_size": 4, "total_stars": 34,
                                       "top_languages": ["Python", "TypeScript", "Go"]})
        self.assertIn("4 public repositories", bullet)
        self.assertIn("Python, TypeScript", bullet)
        self.assertIn("34 stars across the sample", bullet)

    def test_parse_linkedin_text_profile_extracts_sections(self):
        linkedin_text = """John Doe
Software Engineer | Ex-Google Intern | CS @ Stanford
San Francisco Bay Area

Experience
Acme Corporation
Software Engineering Intern
June 2023 - August 2023 (3 months)
- Developed Python microservices.

Education
Stanford University
Bachelor of Science, Computer Science
2020 - 2024

Skills
Python • FastAPI • React • PostgreSQL • Docker
"""
        parsed = parse_linkedin_text_profile(linkedin_text)
        self.assertEqual("John Doe", parsed["name"])
        self.assertIn("Software Engineer", parsed["headline"])
        self.assertIn("Stanford University", parsed["education"])
        self.assertIn("python", parsed["skills"])
        self.assertIn("fastapi", parsed["skills"])
        self.assertIn("docker", parsed["skills"])
