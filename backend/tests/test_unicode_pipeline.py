from io import BytesIO
import unittest
from unittest import TestCase

from support import ApiHarness

from pypdf import PdfReader
from reportlab.pdfgen import canvas

from services import ats_pdf_service
from services.ats_pdf_service import generate_ats_pdf
from services.text_cleaner import TextCleaner


SOURCE = (
    "Aarav Sharma — Pune\n"
    "aarav@example.com\n"
    "EXPERIENCE\n"
    "• Saved ₹2 lakh/yr for the team’s budget\n"
    "▪ Café app in Zürich\n"
    "– Led the विकास team"
)


def pdf_text(data: bytes) -> str:
    return "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages)


def pdf_with_pages(count: int) -> bytes:
    buffer = BytesIO()
    document = canvas.Canvas(buffer)
    for page in range(count):
        document.drawString(72, 720, f"Page {page + 1} Python developer")
        document.showPage()
    document.save()
    return buffer.getvalue()


class UnicodeCleaningTests(TestCase):
    def test_clean_keeps_unicode_code_points(self):
        cleaned = TextCleaner.clean_text(SOURCE)
        for text in ["—", "₹", "Café", "Zürich", "विकास", "team’s"]:
            self.assertIn(text, cleaned)

    def test_bullet_glyphs_become_canonical_markers(self):
        cleaned = TextCleaner.clean_text(SOURCE).splitlines()
        self.assertIn("- Saved ₹2 lakh/yr for the team’s budget", cleaned)
        self.assertIn("- Café app in Zürich", cleaned)
        self.assertIn("- Led the विकास team", cleaned)

    def test_dash_inside_a_line_is_not_a_bullet(self):
        cleaned = TextCleaner.clean_text("Aarav Sharma — Pune").splitlines()
        self.assertEqual(["Aarav Sharma — Pune"], cleaned)

    def test_nfc_composes_accents(self):
        decomposed = "Café"
        self.assertEqual("Café", TextCleaner.clean_text(decomposed))


class UnicodePdfTests(TestCase):
    def test_latin_punctuation_survives_pdf(self):
        text = pdf_text(generate_ats_pdf(TextCleaner.clean_text(SOURCE)).getvalue())
        for expected in ["Café", "Zürich", "—", "’"]:
            self.assertIn(expected, text)

    @unittest.skipUnless(ats_pdf_service.UNICODE_FONT_FAMILY == "NotoSans",
                         "Noto Sans font files are not bundled yet")
    def test_rupee_survives_pdf_with_noto(self):
        text = pdf_text(generate_ats_pdf(TextCleaner.clean_text(SOURCE)).getvalue())
        self.assertIn("₹2", text)


class UploadLimitTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.h.login_as(self.h.make_user("asha@example.com"))

    def tearDown(self):
        self.h.close()

    def _upload(self, data: bytes, name="resume.pdf"):
        return self.h.client.post("/resume/upload", files={"file": (name, data, "application/pdf")})

    def test_upload_rejects_more_than_10_pages(self):
        response = self._upload(pdf_with_pages(11))
        self.assertEqual(413, response.status_code)
        self.assertIn("10 pages", response.json()["detail"])

    def test_upload_rejects_over_5mb(self):
        response = self._upload(b"%PDF-1.4\n" + b"0" * (5 * 1024 * 1024 + 1))
        self.assertEqual(413, response.status_code)
        self.assertIn("5 MB", response.json()["detail"])
