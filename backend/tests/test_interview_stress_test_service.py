from pathlib import Path
import sys
from unittest import TestCase

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.interview_stress_test_service import generate_resume_defense_matrix


class InterviewPracticeServiceTests(TestCase):
    def test_practice_has_no_model_answers(self):
        practice = generate_resume_defense_matrix("Used Docker.", "Requires Docker experience.")
        self.assertEqual("practice_topics", practice.get("kind"))
        self.assertEqual("rule:topic-detector-v1", practice.get("provenance"))
        self.assertNotIn("drill_down_questions", practice)
        for item in practice["topics"]:
            self.assertNotIn("model_answer", item)
            self.assertNotIn("model_interview_answer", item)

    def test_generates_questions_with_excerpts_and_answer_checklists(self):
        resume = "Optimized PostgreSQL queries and reduced latency by 45%.\nBuilt Docker containers."
        posting = "Seeking an engineer with PostgreSQL indexing and AWS experience."
        practice = generate_resume_defense_matrix(resume, posting, "Example Company")

        self.assertEqual("Example Company", practice["company"])
        self.assertGreaterEqual(len(practice["topics"]), 2)
        first = practice["topics"][0]
        self.assertEqual("databases", first["topic"])
        self.assertIn(first["resume_excerpt"], resume)
        self.assertIn(first["job_excerpt"], posting)
        self.assertGreaterEqual(len(first["answer_checklist"]), 2)
        self.assertNotIn("defense_confidence_score", practice)
        self.assertNotIn("model_interview_answer", first)

    def test_job_only_topic_does_not_claim_resume_experience(self):
        practice = generate_resume_defense_matrix("", "Requires Kubernetes.", "")
        question = practice["topics"][0]
        self.assertIsNone(question["resume_excerpt"])
        self.assertEqual("Requires Kubernetes.", question["job_excerpt"])

    def test_general_project_checklist_for_unmatched_topics(self):
        practice = generate_resume_defense_matrix("Organized a community event.", "", "")
        self.assertEqual("project", practice["topics"][0]["topic"])

    def test_empty_input_yields_no_questions(self):
        self.assertEqual([], generate_resume_defense_matrix("", "", "")["topics"])
