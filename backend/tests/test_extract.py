from pathlib import Path
import sys
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ingest.extract import extract_facts


class ExtractFactsTests(TestCase):
    def facts(self, description, compensation=None):
        return extract_facts("Software Engineer Intern", description, compensation)

    def test_lpa_range(self):
        evidence = "Compensation is ₹6–9 LPA."
        self.assertEqual(self.facts(evidence)["salary"], {
            "min": 600000, "max": 900000, "currency": "INR", "period": "year", "evidence": evidence,
        })

    def test_monthly_stipend(self):
        evidence = "Internship stipend ₹30,000/month."
        self.assertEqual(self.facts(evidence)["salary"], {
            "min": 30000, "max": 30000, "currency": "INR", "period": "month", "evidence": evidence,
        })

    def test_usd_range(self):
        salary = self.facts("The annual base salary is $75,000–$90,000.")["salary"]
        self.assertEqual((salary["min"], salary["max"], salary["currency"], salary["period"]), (75000, 90000, "USD", "year"))

    def test_years_range_and_plus(self):
        self.assertEqual(self.facts("Requires 1–2 years of experience.")["years"]["max"], 2)
        self.assertEqual(self.facts("At least 3+ years of Java experience required.")["years"], {
            "min": 3, "max": None, "evidence": "At least 3+ years of Java experience required.",
        })

    def test_batch_years_list(self):
        evidence = "Open to 2025/2026 batch."
        self.assertEqual(self.facts(evidence)["batch_years"], {"values": [2025, 2026], "evidence": evidence})

    def test_us_work_auth(self):
        evidence = "You must be authorized to work in the US."
        self.assertEqual(self.facts(evidence)["work_auth"], {"requirement": "United States", "evidence": evidence})

    def test_no_fact_without_evidence(self):
        facts = self.facts("Join us to build great products.")
        for value in ("salary", "years", "batch_years", "work_auth", "degree"):
            self.assertIsNone(facts[value])
        self.assertEqual(facts["must_haves"], [])
        self.assertEqual(facts["preferred"], [])

    def test_company_founding_years_not_experience(self):
        self.assertIsNone(self.facts("We were founded 10 years ago.")["years"])
        self.assertIsNone(self.facts("Join our team with 20 years of combined experience.")["years"])

    def test_requirement_sections_preserve_evidence(self):
        facts = self.facts("Requirements:\n- Python and PostgreSQL\n- Bachelor's degree\nPreferred qualifications:\n- Docker\nBenefits:\n- Flexible hours")
        self.assertEqual([row["text"] for row in facts["must_haves"]], ["Python and PostgreSQL", "Bachelor's degree"])
        self.assertEqual(facts["preferred"], [{"text": "Docker", "evidence": "- Docker"}])
        self.assertEqual(facts["degree"]["evidence"], "- Bachelor's degree")

    def test_provider_compensation_takes_precedence(self):
        provider = {
            "min": 72000, "max": 80000, "currency": "USD", "period": "year",
            "evidence": "USD 72,000–80,000 per year",
        }
        self.assertEqual(self.facts("Annual salary is $55,000–$60,000.", provider)["salary"], provider)
