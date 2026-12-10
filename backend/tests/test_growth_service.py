from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch


BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from support import ApiHarness, seed_owned_resources

from models.growth_priority_model import GrowthPriority
from models.resume_version_model import ResumeVersion
from services.growth_service import (
    build_growth_plan,
    complete_growth_priority,
    get_skill_blueprint,
    verify_github_growth_submission,
)


class GrowthServiceTests(TestCase):
    def test_plan_uses_recurring_real_job_gaps_and_stops_at_three(self):
        versions = [
            {"missing_skills": ["docker", "kubernetes", "aws"]},
            {"missing_skills": ["docker", "kubernetes", "sql"]},
            {"missing_skills": ["docker", "react"]},
        ]

        plan = build_growth_plan(versions)

        self.assertEqual(["docker", "kubernetes", "aws"], [item["skill"] for item in plan])
        self.assertEqual(3, plan[0]["job_count"])
        self.assertEqual(3, len(plan))
        self.assertIn("evidence", plan[0]["next_action"].lower())

    def test_no_versions_means_no_generic_learning_plan(self):
        self.assertEqual([], build_growth_plan([]))

    def test_skill_dedupe_casefold(self):
        plan = build_growth_plan([{"missing_skills": ["Docker", "docker"]}, {"missing_skills": ["DOCKER"]}])
        self.assertEqual([("docker", 2)], [(item["skill_key"], item["job_count"]) for item in plan])

    def test_completion_requires_an_evidence_link_or_explicit_external_confirmation(self):
        with self.assertRaisesRegex(ValueError, "evidence"):
            complete_growth_priority(evidence_url="", external_confirmation=False)

        linked = complete_growth_priority(
            evidence_url="https://github.com/student/project",
            external_confirmation=False,
        )
        self.assertEqual("evidence_link", linked["completion_source"])

        external = complete_growth_priority(
            evidence_url="",
            external_confirmation=True,
        )
        self.assertEqual("external_confirmation", external["completion_source"])

    def test_skill_blueprint_provides_actionable_spec(self):
        blueprint = get_skill_blueprint("docker")
        self.assertIsNotNone(blueprint)
        self.assertIn("Dockerfile", blueprint["required_files"])
        self.assertTrue(len(blueprint["steps"]) > 0)
        self.assertIn("suggested_bullet", blueprint)

    @patch("services.growth_service._fetch_repo_contents")
    @patch("services.growth_service._fetch_repo_meta")
    def test_verify_submission_approves_valid_repo_contents(self, mock_meta, mock_contents):
        mock_meta.return_value = {"name": "docker-demo", "language": "Python", "fork": False, "size": 120}
        mock_contents.return_value = ["Dockerfile", "docker-compose.yml", "main.py", "requirements.txt"]

        result = verify_github_growth_submission("https://github.com/student/docker-demo", "docker")
        self.assertTrue(result["verified"])
        self.assertIn("Dockerfile", result["detected_files"])
        self.assertEqual(["Dockerfile", "docker-compose.yml"], result["matched_files"])
        self.assertNotIn("generated_bullet", result)

    @patch("services.growth_service._fetch_repo_contents")
    @patch("services.growth_service._fetch_repo_meta")
    def test_verify_submission_rejects_empty_or_irrelevant_repo(self, mock_meta, mock_contents):
        mock_meta.return_value = {"name": "empty-repo", "language": "HTML", "fork": False, "size": 5}
        mock_contents.return_value = ["README.md"]

        result = verify_github_growth_submission("https://github.com/student/empty-repo", "docker")
        self.assertFalse(result["verified"])
        self.assertTrue(any("missing" in r.lower() for r in result["reasons"]))


class GrowthPlanRouterTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        user = self.h.make_user("growth@example.test")
        self.h.login_as(user)
        ids = seed_owned_resources(self.h, user)
        version = self.h.db.get(ResumeVersion, ids["version"])
        version.missing_skills = ["Docker", "docker", "unlisted-example"]
        self.h.db.query(GrowthPriority).filter(GrowthPriority.user_id == user.id).delete()
        self.h.db.commit()

    def test_get_plan_does_not_write(self):
        response = self.h.client.get("/growth/plan")
        self.assertEqual(200, response.status_code, response.text)
        self.assertEqual([], response.json()["priorities"])
        self.assertEqual(0, self.h.db.query(GrowthPriority).count())

    def test_blueprint_available_flag(self):
        response = self.h.client.post("/growth/plan/refresh")
        self.assertEqual(200, response.status_code, response.text)
        by_skill = {item["skill_key"]: item for item in response.json()["priorities"]}
        self.assertTrue(by_skill["docker"]["blueprint_available"])
        self.assertFalse(by_skill["unlisted-example"]["blueprint_available"])
        self.assertIsNone(by_skill["unlisted-example"]["blueprint_title"])
        self.assertEqual(2, self.h.db.query(GrowthPriority).count())

