from io import BytesIO
from pathlib import Path
import sys
import tempfile
from unittest import TestCase

from docx import Document


BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.docx_resume_service import create_tailored_docx


class DocxResumeServiceTests(TestCase):
    def test_export_keeps_template_structure_while_applying_approved_text(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            original_path = Path(temp_dir) / "resume.docx"
            document = Document()
            document.sections[0].header.paragraphs[0].text = "Student Name"
            heading = document.add_paragraph("Projects", style="Heading 1")
            heading.runs[0].bold = True
            document.add_paragraph("Built a Python API")
            table = document.add_table(rows=1, cols=1)
            table.cell(0, 0).text = "Education"
            document.sections[0].footer.paragraphs[0].text = "Page footer"
            document.save(original_path)

            exported = create_tailored_docx(
                str(original_path),
                "Projects\nBuilt a Python API\nEducation",
                "Projects\nBuilt a FastAPI service\nEducation",
            )
            result = Document(BytesIO(exported.getvalue()))

        self.assertEqual("Student Name", result.sections[0].header.paragraphs[0].text)
        self.assertEqual("Page footer", result.sections[0].footer.paragraphs[0].text)
        self.assertEqual(1, len(result.tables))
        self.assertEqual("Heading 1", result.paragraphs[0].style.name)
        self.assertTrue(result.paragraphs[0].runs[0].bold)
        self.assertEqual("Built a FastAPI service", result.paragraphs[1].text)
        self.assertEqual("Education", result.tables[0].cell(0, 0).text)


def _make_docx(path, rows):
    """rows: list of (text, style) pairs."""
    document = Document()
    for text, style in rows:
        document.add_paragraph(text, style=style)
    document.save(path)


def _export(rows, base, approved):
    with tempfile.TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "resume.docx"
        _make_docx(path, rows)
        exported = create_tailored_docx(str(path), base, approved)
        return [(p.text, p.style.name) for p in Document(BytesIO(exported.getvalue())).paragraphs]


ROWS = [
    ("Asha Rao", "Title"),
    ("Projects", "Heading 1"),
    ("Built a Python API", "List Bullet"),
    ("Shipped a React app", "List Bullet"),
    ("Education", "Heading 1"),
    ("B.Tech CSE — 2026, ₹ scholarship", "Normal"),
]
BASE = "\n".join(text for text, _ in ROWS)


class DiffBasedDocxExportTests(TestCase):
    def test_delete_line_does_not_shift_styles(self):
        approved = BASE.replace("Built a Python API\n", "")
        result = _export(ROWS, BASE, approved)
        self.assertEqual(("Shipped a React app", "List Bullet"), result[2])
        self.assertEqual(("Education", "Heading 1"), result[3])
        self.assertEqual(5, len(result))

    def test_insert_clones_neighbor_style(self):
        approved = BASE.replace("Shipped a React app", "Shipped a React app\nWrote CI with GitHub Actions")
        result = _export(ROWS, BASE, approved)
        self.assertEqual(("Wrote CI with GitHub Actions", "List Bullet"), result[4])
        self.assertEqual(("Education", "Heading 1"), result[5])

    def test_replace_keeps_paragraph_style(self):
        approved = BASE.replace("Built a Python API", "Designed a FastAPI service")
        result = _export(ROWS, BASE, approved)
        self.assertEqual(("Designed a FastAPI service", "List Bullet"), result[2])

    def test_reorder_sections(self):
        approved = "\n".join(["Asha Rao", "Education", "B.Tech CSE — 2026, ₹ scholarship",
                              "Projects", "Built a Python API", "Shipped a React app"])
        result = _export(ROWS, BASE, approved)
        self.assertEqual(approved.splitlines(), [text for text, _ in result])
        self.assertEqual(("Projects", "Heading 1"), result[3])

    def test_unchanged_export_preserves_every_paragraph(self):
        self.assertEqual(ROWS, _export(ROWS, BASE, BASE))

    def test_docx_preserves_unicode(self):
        approved = BASE.replace("Built a Python API", "Saved ₹2 lakh at Café Labs")
        result = _export(ROWS, BASE, approved)
        self.assertEqual("Saved ₹2 lakh at Café Labs", result[2][0])
        self.assertEqual("B.Tech CSE — 2026, ₹ scholarship", result[5][0])

    def test_cleaned_bullet_marker_is_not_doubled(self):
        rows = [("Projects", "Heading 1"), ("• Built a Python API", "Normal")]
        base = "Projects\n- Built a Python API"
        result = _export(rows, base, "Projects\n- Built a FastAPI service")
        self.assertEqual("• Built a FastAPI service", result[1][0])

    def test_empty_template_gets_plain_paragraphs(self):
        self.assertEqual([("Asha Rao", "Normal"), ("Python", "Normal")], _export([], "", "Asha Rao\nPython"))
