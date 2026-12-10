from pathlib import Path
import sys
from unittest import TestCase


BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.job_discovery_service import (
    _is_spam_training_program,
    build_search_query,
    deduplicate_jobs,
    is_fresher_job,
    is_job_page,
    normalize_tavily_job,
    run_job_search,
    search_serpapi,
    search_tavily,
)


class JobDiscoveryServiceTests(TestCase):
    def test_search_query_keeps_the_students_words(self):
        query = build_search_query("Python backend developer", "Bengaluru", "internship")

        self.assertIn("Python backend developer", query)
        self.assertIn("Bengaluru", query)
        self.assertIn("internship", query)
        self.assertIn("fresher", query)

    def test_articles_are_not_treated_as_jobs(self):
        self.assertFalse(
            is_job_page(
                "https://example.com/blog/best-python-careers",
                "Ten Python careers to consider",
                "Read our guide and join our course",
            )
        )

    def test_article_on_a_trusted_domain_is_still_not_a_job(self):
        self.assertFalse(
            is_job_page(
                "https://www.linkedin.com/pulse/how-to-find-a-graduate-job",
                "How to find a graduate job",
                "Read this guide before you apply",
            )
        )

    def test_company_career_pages_are_accepted(self):
        self.assertTrue(
            is_job_page(
                "https://jobs.lever.co/acme/abc123",
                "Graduate Software Engineer - Acme",
                "Apply for this full-time opening",
            )
        )

    def test_tavily_job_needs_a_company_name(self):
        job = normalize_tavily_job(
            {
                "title": "Graduate Software Engineer | Acme Careers",
                "url": "https://careers.acme.example/jobs/graduate-software-engineer",
                "content": "Acme is hiring a graduate software engineer in Bengaluru. Apply now.",
            }
        )

        self.assertIsNotNone(job)
        self.assertEqual("Graduate Software Engineer", job["title"])
        self.assertEqual("Acme", job["company"])
        self.assertEqual("candidate", job["verification_status"])

    def test_senior_jobs_are_removed_from_the_fresher_feed(self):
        self.assertFalse(is_fresher_job("Senior Backend Engineer", "Requires 5+ years of experience"))
        self.assertFalse(is_fresher_job("Backend Engineer", "Requires 4-6 years of experience"))
        self.assertTrue(is_fresher_job("Graduate Backend Engineer", "Open to freshers and 0-2 years experience"))

    def test_fresher_job_not_disqualified_by_company_history_or_degree_year(self):
        self.assertTrue(
            is_fresher_job(
                "Junior Software Engineer",
                "Acme was founded 10 years ago. We are looking for fresh graduates with 0-1 years experience.",
            )
        )
        self.assertTrue(
            is_fresher_job(
                "Associate Developer",
                "Must have completed B.Tech/BE within the last 3 years. Fresher role.",
            )
        )

    def test_search_query_excludes_training_bootcamps(self):
        query = build_search_query("Python developer")
        self.assertIn("-training", query)
        self.assertIn("-bootcamp", query)
        self.assertIn("-curriculum", query)

    def test_bootcamp_and_pulse_pages_are_rejected(self):
        self.assertFalse(
            is_job_page(
                "https://example.com/bootcamp/python-fullstack",
                "Full Stack Web Development Bootcamp",
                "Enroll today and get job assistance",
            )
        )
        self.assertFalse(
            is_job_page(
                "https://example.com/training/react-internship-program",
                "React Internship Training Program with Certificate",
                "Pay fee to join summer training internship",
            )
        )

    def test_same_job_from_two_sources_is_returned_once(self):
        jobs = [
            {
                "title": "Graduate Engineer",
                "company": "Acme",
                "url": "https://acme.example/jobs/123?utm_source=google",
                "source": "Google Jobs",
            },
            {
                "title": "Graduate Engineer",
                "company": "Acme",
                "url": "https://acme.example/jobs/123",
                "source": "Tavily",
            },
        ]

        result = deduplicate_jobs(jobs)

        self.assertEqual(1, len(result))
        self.assertEqual(["Google Jobs", "Tavily"], result[0]["sources"])

    def test_one_provider_can_fail_without_losing_other_results(self):
        def working_provider(_query):
            return {"jobs": [{
                "title": "Junior Python Developer",
                "company": "Acme",
                "location": "Bengaluru",
                "description": "Entry-level role for graduates",
                "url": "https://jobs.lever.co/acme/123",
                "source": "Google Jobs",
            }], "failed_sources": []}

        def failing_provider(_query):
            return {"jobs": [], "failed_sources": ["Tavily"]}

        result = run_job_search(
            "Python developer",
            "Bengaluru",
            "full-time",
            providers=[working_provider, failing_provider],
        )

        self.assertEqual(1, len(result["jobs"]))
        self.assertEqual(["Some sources were unavailable."], result["warnings"])

    # --- Tavily Dual-Key & Resilience Tests ---
    def test_tavily_search_executes_with_tavily_api_key(self):
        from unittest.mock import MagicMock, patch
        with patch.dict("os.environ", {"TAVILY_API_KEY": "test_tavily_key"}, clear=True):
            mock_module = MagicMock()
            mock_client = MagicMock()
            mock_client.search.return_value = {"results": []}
            mock_module.TavilyClient.return_value = mock_client
            with patch.dict("sys.modules", {"tavily": mock_module}):
                result = search_tavily({"role": "python developer", "location": None, "employment_type": None})
                mock_module.TavilyClient.assert_called_once_with(api_key="test_tavily_key")
                self.assertEqual({"jobs": [], "failed_sources": []}, result)

    def test_tavily_search_executes_with_tavily_search_api_key(self):
        from unittest.mock import MagicMock, patch
        with patch.dict("os.environ", {"TAVILY_SEARCH_API_KEY": "test_alt_key"}, clear=True):
            mock_module = MagicMock()
            mock_client = MagicMock()
            mock_client.search.return_value = {"results": []}
            mock_module.TavilyClient.return_value = mock_client
            with patch.dict("sys.modules", {"tavily": mock_module}):
                result = search_tavily({"role": "python developer", "location": None, "employment_type": None})
                mock_module.TavilyClient.assert_called_once_with(api_key="test_alt_key")
                self.assertEqual([], result["jobs"])

    def test_tavily_search_unconfigured_returns_clean_warning(self):
        from unittest.mock import patch
        with patch.dict("os.environ", {}, clear=True):
            result = search_tavily({"role": "python", "location": None, "employment_type": None})
            self.assertEqual({"jobs": [], "failed_sources": []}, result)

    def test_tavily_search_exception_is_handled_gracefully(self):
        from unittest.mock import MagicMock, patch
        with patch.dict("os.environ", {"TAVILY_API_KEY": "test_key"}, clear=True):
            mock_module = MagicMock()
            mock_client = MagicMock()
            mock_client.search.side_effect = ConnectionError("Tavily request failed using test_key")
            mock_module.TavilyClient.return_value = mock_client
            with patch.dict("sys.modules", {"tavily": mock_module}):
                result = search_tavily({"role": "python", "location": None, "employment_type": None})
                self.assertEqual({"jobs": [], "failed_sources": ["Tavily"]}, result)

    # --- SerpAPI & Fallback Tests ---
    def test_serpapi_unconfigured_returns_clean_warning(self):
        from unittest.mock import patch
        with patch.dict("os.environ", {}, clear=True):
            result = search_serpapi({"role": "python", "location": None, "employment_type": None})
            self.assertEqual({"jobs": [], "failed_sources": []}, result)

    def test_serpapi_search_exception_returns_clean_warning(self):
        from unittest.mock import patch
        from requests import HTTPError

        provider_error = HTTPError("403 Client Error for url: https://serpapi.com/search.json?api_key=test_serp_key")
        with patch.dict("os.environ", {"SERPAPI_API_KEY": "test_serp_key"}):
            with patch("requests.get", side_effect=provider_error):
                result = search_serpapi({"role": "python", "location": None, "employment_type": None})
                self.assertEqual({"jobs": [], "failed_sources": ["SerpAPI"]}, result)

    def test_provider_fallback_when_serpapi_fails_and_tavily_succeeds(self):
        def failing_serpapi(_query):
            return {"jobs": [], "failed_sources": ["SerpAPI"]}

        def working_tavily(_query):
            return {"jobs": [{
                "title": "Graduate Python Engineer",
                "company": "Acme",
                "location": "Bengaluru",
                "description": "Full-time opening for 2026 graduates.",
                "url": "https://jobs.lever.co/acme/123",
                "source": "Tavily",
            }], "failed_sources": []}

        result = run_job_search("Python", providers=[failing_serpapi, working_tavily])
        self.assertEqual(1, len(result["jobs"]))
        self.assertEqual("Graduate Python Engineer", result["jobs"][0]["title"])
        self.assertEqual(["Some sources were unavailable."], result["warnings"])

    # --- Query Negative Terms Tests ---
    def test_search_query_contains_exhaustive_negative_terms(self):
        query = build_search_query("Frontend Engineer", "Remote", "full-time")
        for term in ("-course", "-courses", "-training", "-trainings", "-bootcamp", "-bootcamps", "-tutorial", "-curriculum", "-syllabus", "-degree"):
            self.assertIn(term, query)

    def test_search_query_safely_handles_none_and_whitespace(self):
        query = build_search_query(None, " ", "  ")
        self.assertIn("fresher graduate entry level", query)
        self.assertIn("-bootcamp", query)

    # --- Body Text Anti-Spam Heuristic Tests ---
    def test_body_anti_spam_detects_candidate_fees(self):
        self.assertTrue(_is_spam_training_program("Junior Developer", "Candidates must pay a registration fee of INR 1000 before joining."))
        self.assertTrue(_is_spam_training_program("React Trainee", "Training fee: Rs 15000 payable upon registration."))
        self.assertTrue(_is_spam_training_program("Software Intern", "A refundable security deposit of 5000 is required for onboarding."))
        self.assertTrue(_is_spam_training_program("Graduate Engineer", "Pay a small processing fee of $50 to apply."))

    def test_body_anti_spam_detects_placement_guarantees_and_isas(self):
        self.assertTrue(_is_spam_training_program("Python Developer", "100% placement guarantee course with top hiring partners."))
        self.assertTrue(_is_spam_training_program("Web Developer", "Pay after placement ISA of 15% after securing a job."))
        self.assertTrue(_is_spam_training_program("Full Stack Engineer", "Assured placement program after 6 months of training."))

    def test_body_anti_spam_detects_course_and_batch_enrollment(self):
        self.assertTrue(_is_spam_training_program("Junior Programmer", "Enroll today for our winter batch. Limited seats available."))
        self.assertTrue(_is_spam_training_program("Backend Trainee", "Batch starts on 1st November. Course duration: 12 weeks."))
        self.assertTrue(_is_spam_training_program("Java Intern", "Training cum placement program with certification."))

    def test_body_anti_spam_detects_equipment_deposit_scam(self):
        self.assertTrue(_is_spam_training_program("Software Engineer Fresher", "Pay security deposit for laptop and assets."))

    def test_body_anti_spam_allows_legitimate_job_descriptions(self):
        self.assertFalse(_is_spam_training_program("Junior Software Engineer", "Acme is hiring graduates. We provide comprehensive hands-on training and mentorship."))
        self.assertFalse(_is_spam_training_program("Associate Machine Learning Engineer", "Work with machine learning model training pipelines. 0-2 years experience."))
        self.assertFalse(_is_spam_training_program("Backend Engineer", "Company offers learning & development budget for external courses and certifications."))

    def test_run_job_search_filters_out_spam_training_jobs(self):
        def provider_with_spam(_query):
            return {"jobs": [
                {
                    "title": "Graduate Python Developer",
                    "company": "Acme",
                    "location": "Bengaluru",
                    "description": "Full-time opening for graduates. Comprehensive mentorship provided.",
                    "url": "https://jobs.lever.co/acme/python-grad",
                    "source": "MockProvider",
                },
                {
                    "title": "Python Internship",
                    "company": "TrainingInstitute",
                    "location": "Remote",
                    "description": "Internship cum placement program. Registration fee of Rs 2500 required.",
                    "url": "https://jobs.lever.co/training/intern",
                    "source": "MockProvider",
                },
            ], "failed_sources": []}

        result = run_job_search("Python", providers=[provider_with_spam])
        self.assertEqual(1, len(result["jobs"]))
        self.assertEqual("Graduate Python Developer", result["jobs"][0]["title"])

    # --- Fresher Experience Classifier Tests ---
    def test_is_fresher_job_isolates_company_and_mentor_experience(self):
        self.assertTrue(is_fresher_job("Junior Backend Engineer", "Acme has 10+ years of experience in finance. Freshers welcome."))
        self.assertTrue(is_fresher_job("Junior Developer", "Work with mentors who have 8+ years of experience."))
        self.assertTrue(is_fresher_job("Associate Engineer", "Over 20 years of experience delivering cloud solutions worldwide. Entry level role."))
        self.assertTrue(is_fresher_job("Software Engineer", "Acme was founded 10 years ago. Looking for fresh graduates."))

    def test_is_fresher_job_accepts_0_to_3_years_experience(self):
        self.assertTrue(is_fresher_job("Junior Engineer", "Requires 0-3 years experience."))
        self.assertTrue(is_fresher_job("Junior Engineer", "Requires 3 years of experience."))
        self.assertTrue(is_fresher_job("Junior Engineer", "0 to 3 years of experience required."))
        self.assertFalse(is_fresher_job("Developer", "Requires 5+ years of experience."))
        self.assertFalse(is_fresher_job("Developer", "Minimum 4-6 years of experience required."))

    def test_fresher_job_accepts_0_to_3_years_experience_ranges(self):
        self.assertTrue(is_fresher_job("Software Engineer", "0-3 years experience required"))
        self.assertTrue(is_fresher_job("Junior Developer", "Looking for entry level devs with 0 to 3 years of experience."))
        self.assertTrue(is_fresher_job("Associate Engineer", "1-3 years experience in web development."))
        self.assertTrue(is_fresher_job("Backend Developer", "Open to freshers and 0-2 years experience."))

    def test_fresher_job_not_disqualified_by_company_history_and_capability(self):
        self.assertTrue(
            is_fresher_job(
                "Software Engineer",
                "Acme has 10 years in business. Looking for candidates with 0-3 years experience.",
            )
        )
        self.assertTrue(
            is_fresher_job(
                "Junior Engineer",
                "With over 15+ years of experience delivering cloud solutions, Acme is hiring a Junior Engineer.",
            )
        )
        self.assertTrue(
            is_fresher_job(
                "Associate Developer",
                "We are a 10 years old startup looking for fresh talent. 0-1 years exp.",
            )
        )

    def test_fresher_job_not_disqualified_by_mentorship_or_reporting(self):
        self.assertTrue(
            is_fresher_job(
                "Junior Backend Developer",
                "You will be mentored by senior engineers. 0-2 years experience required.",
            )
        )
        self.assertTrue(
            is_fresher_job(
                "Graduate Software Engineer",
                "Work closely with principal architect and tech lead. Freshers welcome.",
            )
        )
        self.assertTrue(
            is_fresher_job(
                "Associate Engineer",
                "Reports directly to the Director of Technology. Fresher opening.",
            )
        )

    def test_non_senior_lead_titles_are_accepted(self):
        self.assertTrue(is_fresher_job("Lead Generation Executive", "Marketing role for freshers"))
        self.assertTrue(is_fresher_job("Leadership Trainee", "Graduate trainee rotational program"))
        self.assertTrue(is_fresher_job("Management Trainee", "Open to 2024 graduates"))

    def test_senior_requirements_are_strictly_rejected(self):
        self.assertFalse(is_fresher_job("Software Engineer", "Requires 3+ years of experience."))
        self.assertFalse(is_fresher_job("Software Engineer", "Minimum 3 years of experience in Python."))
        self.assertFalse(is_fresher_job("Software Engineer", "Candidate must have 4 years experience."))
        self.assertFalse(is_fresher_job("Python Developer", "Looking for developer with 3-5 years experience."))
        self.assertFalse(is_fresher_job("Tech Lead", "Python developer"))
        self.assertFalse(is_fresher_job("Director of Product", "Lead product roadmap"))

    # --- Saved Jobs Route Structure & Handlers Tests ---
    def test_saved_jobs_route_precedes_job_id_route_to_prevent_collision(self):
        source = (BACKEND_ROOT / "routers/job_router.py").read_text(encoding="utf-8")
        saved_pos = source.find('@router.get("/saved"')
        job_id_pos = source.find('@router.get("/{job_id}"')

        self.assertNotEqual(-1, saved_pos, "GET /saved route not found in job_router.py")
        self.assertNotEqual(-1, job_id_pos, "GET /{job_id} route not found in job_router.py")
        self.assertLess(saved_pos, job_id_pos, "GET /saved must be declared BEFORE GET /{job_id}")

    def test_unsave_route_is_defined_in_job_router(self):
        source = (BACKEND_ROOT / "routers/job_router.py").read_text(encoding="utf-8")
        self.assertIn('@router.post("/{job_id}/unsave"', source)

    def test_saved_jobs_handler_logic(self):
        from unittest.mock import MagicMock, patch
        mock_fastapi = MagicMock()
        mock_router = MagicMock()
        mock_router.get.side_effect = lambda *args, **kwargs: (lambda f: f)
        mock_router.post.side_effect = lambda *args, **kwargs: (lambda f: f)
        mock_fastapi.APIRouter.return_value = mock_router

        modules_to_mock = {
            "fastapi": mock_fastapi,
            "passlib": MagicMock(),
            "passlib.context": MagicMock(),
            "models.database": MagicMock(),
            "models.application_model": MagicMock(),
            "models.job_model": MagicMock(),
            "models.user_job_model": MagicMock(),
            "models.schemas": MagicMock(),
            "models.user_model": MagicMock(),
            "utils.auth": MagicMock(),
        }

        with patch.dict("sys.modules", modules_to_mock):
            if "routers.job_router" in sys.modules:
                del sys.modules["routers.job_router"]
            from routers import job_router

            mock_db = MagicMock()
            mock_user = MagicMock(id=1)
            mock_job = MagicMock(
                id="job_saved_1",
                title="Graduate Python Developer",
                company="Acme",
                location="Bengaluru",
                employment_type="full-time",
                experience_level="Entry level",
                skills=["python"],
                description="Graduate opening.",
                salary_range=None,
                url="https://jobs.lever.co/acme/saved1",
                posted_date=None,
                source="Tavily",
                verification_status="candidate",
                fetched_at=None,
            )
            mock_user_job = MagicMock(state="saved")
            mock_chain = mock_db.query.return_value.join.return_value.filter.return_value.order_by.return_value
            mock_chain.all.return_value = [(mock_job, mock_user_job)]

            saved_jobs = job_router.get_saved_jobs(db=mock_db, current_user=mock_user)
            self.assertEqual(1, len(saved_jobs))
            self.assertEqual("job_saved_1", saved_jobs[0]["id"])
            self.assertEqual("saved", saved_jobs[0]["user_state"])

    def test_unsave_job_handler_logic(self):
        from unittest.mock import MagicMock, patch
        mock_fastapi = MagicMock()
        mock_router = MagicMock()
        mock_router.get.side_effect = lambda *args, **kwargs: (lambda f: f)
        mock_router.post.side_effect = lambda *args, **kwargs: (lambda f: f)
        mock_fastapi.APIRouter.return_value = mock_router

        modules_to_mock = {
            "fastapi": mock_fastapi,
            "passlib": MagicMock(),
            "passlib.context": MagicMock(),
            "models.database": MagicMock(),
            "models.application_model": MagicMock(),
            "models.job_model": MagicMock(),
            "models.user_job_model": MagicMock(),
            "models.schemas": MagicMock(),
            "models.user_model": MagicMock(),
            "utils.auth": MagicMock(),
        }

        with patch.dict("sys.modules", modules_to_mock):
            if "routers.job_router" in sys.modules:
                del sys.modules["routers.job_router"]
            from routers import job_router

            mock_db = MagicMock()
            mock_user = MagicMock(id=1)
            mock_job = MagicMock(
                id="job_saved_1",
                title="Graduate Python Developer",
                company="Acme",
                location="Bengaluru",
                employment_type="full-time",
                experience_level="Entry level",
                skills=["python"],
                description="Graduate opening.",
                salary_range=None,
                url="https://jobs.lever.co/acme/saved1",
                posted_date=None,
                source="Tavily",
                verification_status="candidate",
                fetched_at=None,
            )
            mock_user_job = MagicMock(state="saved")
            with patch.object(job_router, "_get_user_job", return_value=(mock_job, mock_user_job)):
                response = job_router.unsave_job("job_saved_1", db=mock_db, current_user=mock_user)
                self.assertEqual("discovered", mock_user_job.state)
                self.assertEqual("discovered", response["user_state"])
                mock_db.commit.assert_called_once()



class NoInventedMetadataTests(TestCase):
    def test_serpapi_result_without_location_or_level_stays_unknown(self):
        from services.job_discovery_service import _normalize_serpapi_job
        job = _normalize_serpapi_job({
            "title": "Backend Developer", "company_name": "Zeta",
            "description": "Build APIs", "share_link": "https://www.google.com/search?ibp=htl;jobs#x",
            "apply_options": [{"link": "https://jobs.lever.co/zeta/1"}],
        })
        self.assertIsNone(job["location"])
        self.assertIsNone(job["experience_level"])

    def test_direct_ats_jobs_keep_provider_posted_date(self):
        from unittest.mock import patch as _patch
        from services.job_discovery_service import search_direct_ats
        posting = {"title": "SWE Intern", "company": "Example", "location": None, "employment_type": None,
                   "description": "Python", "job_url": "https://jobs.lever.co/x/1", "posted_at": "2026-11-30",
                   "experience_level": None, "source": "Lever Public ATS Feed"}
        with _patch("services.ats_feed_service.fetch_direct_ats_jobs",
                    return_value={"jobs": [posting], "failed_sources": []}):
            result = search_direct_ats({"role": "python intern", "location": None, "employment_type": None})
        self.assertEqual([], result["failed_sources"])
        jobs = result["jobs"]
        self.assertEqual("2026-11-30", jobs[0]["posted_date"])
        self.assertIsNone(jobs[0]["experience_level"])
        self.assertIsNone(jobs[0]["employment_type"])


FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"


class QuerySemanticsAndSpamTests(TestCase):
    def test_airbnb_anti_fraud_footer_is_not_spam(self):
        from services.job_discovery_service import is_spam_training_program
        text = (FIXTURE_DIR / "spam" / "airbnb_footer.txt").read_text(encoding="utf-8")
        title, description = text.split("\n", 1)
        self.assertFalse(is_spam_training_program({"title": title, "description": description, "source": "Google Jobs"}))

    def test_verified_ats_postings_skip_the_spam_filter(self):
        from services.job_discovery_service import is_spam_training_program
        self.assertFalse(is_spam_training_program({
            "title": "SWE", "description": "registration fee of Rs 500", "verification_status": "verified_ats"}))

    def test_paid_bootcamp_still_spam(self):
        from services.job_discovery_service import is_spam_training_program
        self.assertTrue(is_spam_training_program({
            "title": "Python Developer Trainee",
            "description": "Pay a refundable registration fee of Rs 5000. 100% placement guarantee.",
            "source": "Tavily"}))

    def test_title_match_requires_all_tokens(self):
        from services.job_discovery_service import title_matches
        self.assertFalse(title_matches("python developer", "Sales Manager, Python Partners"))
        self.assertTrue(title_matches("python developer", "Junior Python Developer"))

    def test_title_match_synonyms(self):
        from services.job_discovery_service import title_matches
        self.assertTrue(title_matches("backend engineer", "Back-End Engineer I"))
        self.assertTrue(title_matches("swe intern", "Software Engineer Intern"))
        self.assertTrue(title_matches("sde", "Software Development Engineer"))
        self.assertTrue(title_matches("ml engineer", "Machine Learning Engineer"))

    def test_location_match_uses_structured_fields(self):
        from services.job_discovery_service import location_matches
        self.assertTrue(location_matches("Bengaluru", {"location": "Bengaluru, India"}))
        self.assertTrue(location_matches("Bangalore", {"location": "Bengaluru, India"}))
        self.assertFalse(location_matches("India", {"location": "San Francisco, CA"}))
        self.assertTrue(location_matches("India", {"location": "Remote", "is_remote": True}))
        self.assertTrue(location_matches(None, {"location": "Anywhere"}))

    def test_role_family_guard_drops_sales_for_engineering_query(self):
        from services.job_discovery_service import role_family_allows
        self.assertFalse(role_family_allows("python developer", "Account Executive, Developer Tools"))
        self.assertFalse(role_family_allows("software engineer", "Technical Recruiter"))
        self.assertTrue(role_family_allows("sales associate", "Sales Associate"))
        self.assertTrue(role_family_allows("python developer", "Python Developer"))

    def test_tavily_never_returns_board_name_as_company(self):
        from services.job_discovery_service import _split_title_and_company
        self.assertEqual(("Python Developer", None), _split_title_and_company("Python Developer - LinkedIn"))
        self.assertEqual(("Backend Engineer", "Zeta"), _split_title_and_company("Zeta hiring Backend Engineer in Bengaluru | LinkedIn"))
        self.assertEqual(("Data Analyst", "Swiggy"), _split_title_and_company("Data Analyst at Swiggy"))
        self.assertEqual(("Java Developer", "Infosys"), _split_title_and_company("Java Developer - Infosys - 0 to 2 years - Naukri.com"))

    def test_providers_receive_structured_query(self):
        seen = []

        def provider(query):
            seen.append(query)
            return {"jobs": [], "failed_sources": []}

        run_job_search("python developer", "Pune", "Internship", providers=[provider])
        self.assertEqual({"role": "python developer", "location": "Pune", "employment_type": "Internship"}, seen[0])

    def test_search_drops_title_and_location_mismatches_from_verified_boards(self):
        def provider(query):
            base = {"description": "Python 0-1 years", "verification_status": "verified_ats", "source": "Greenhouse"}
            return {"jobs": [
                {**base, "title": "Python Developer", "company": "A", "url": "https://boards.greenhouse.io/a/jobs/1", "location": "Pune"},
                {**base, "title": "Python Developer", "company": "B", "url": "https://boards.greenhouse.io/b/jobs/2", "location": "Toronto, Canada"},
                {**base, "title": "Sales Lead, Python", "company": "C", "url": "https://boards.greenhouse.io/c/jobs/3", "location": "Pune"},
            ], "failed_sources": []}

        result = run_job_search("python developer", "Pune", providers=[provider])
        self.assertEqual(["A"], [job["company"] for job in result["jobs"]])

    def test_provider_failures_use_generic_warning(self):
        def failing(query):
            raise RuntimeError("boom")

        result = run_job_search("python developer", providers=[failing])
        self.assertEqual(["Some sources were unavailable."], result["warnings"])

    def test_provider_can_report_partial_failure_with_results(self):
        def provider(_query):
            return {
                "jobs": [{"title": "Python Developer", "company": "Example", "location": "Pune",
                          "url": "https://boards.greenhouse.io/example/jobs/1", "description": "Python 0-1 years",
                          "verification_status": "verified_ats"}],
                "failed_sources": ["Unavailable Board"],
            }

        result = run_job_search("Python Developer", "Pune", providers=[provider])
        self.assertEqual(["Example"], [job["company"] for job in result["jobs"]])
        self.assertEqual(["Some sources were unavailable."], result["warnings"])
