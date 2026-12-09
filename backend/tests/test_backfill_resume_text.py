from io import BytesIO
from pathlib import Path
import tempfile
from unittest import TestCase
from uuid import uuid4

from support import ApiHarness

from docx import Document

from models.resume_model import Resume
from scripts.backfill_resume_text import backfill


def docx_bytes(lines):
    document = Document()
    for line in lines:
        document.add_paragraph(line)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


class BackfillResumeTextTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.user = self.h.make_user("asha@example.com")
        self.dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.dir.cleanup()
        self.h.close()

    def test_reextracts_unicode_and_structure_and_skips_missing_files(self):
        stored = f"{uuid4()}.docx"
        Path(self.dir.name, stored).write_bytes(docx_bytes(["Aarav", "EXPERIENCE", "• Saved ₹2 lakh at Café Labs"]))
        damaged = Resume(id=str(uuid4()), user_id=self.user.id, raw_text="Aarav EXPERIENCE Saved 2 lakh at Cafe Labs",
                         file_type="docx", stored_filename=stored)
        missing = Resume(id=str(uuid4()), user_id=self.user.id, raw_text="kept", file_type="pdf",
                         stored_filename="gone.pdf")
        self.h.db.add_all([damaged, missing])
        self.h.db.commit()

        updated = backfill(self.h.db, Path(self.dir.name))

        self.assertEqual(1, updated)
        self.h.db.refresh(damaged)
        self.assertIn("- Saved ₹2 lakh at Café Labs", damaged.raw_text)
        self.assertEqual("EXPERIENCE", damaged.structure["sections"][0]["title"])
        self.h.db.refresh(missing)
        self.assertEqual("kept", missing.raw_text)
