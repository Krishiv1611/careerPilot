from pathlib import Path
import sys
from unittest import TestCase

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.resume_structure import find_item, item_text, parse_resume, render_resume


SAMPLE = "Asha Rao\nasha@x.com\n\nEXPERIENCE\n• Built API in FastAPI\n• Cut latency 30%\n\nEDUCATION\nB.Tech CSE, 2026\n"


def normalize(text):
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


class ResumeStructureTests(TestCase):
    def test_parse_keeps_header_and_assigns_stable_ids(self):
        structure = parse_resume(SAMPLE)
        self.assertEqual(["Asha Rao", "asha@x.com"], structure["header"])
        first = structure["sections"][0]
        self.assertEqual("EXPERIENCE", first["title"])
        self.assertEqual(["s1.b1", "s1.b2"], [item["id"] for item in first["items"]])
        self.assertEqual("bullet", first["items"][0]["kind"])
        self.assertEqual("line", structure["sections"][1]["items"][0]["kind"])

    def test_ids_are_stable_for_identical_input(self):
        self.assertEqual(parse_resume(SAMPLE), parse_resume(SAMPLE))

    def test_items_record_original_line_index(self):
        structure = parse_resume(SAMPLE)
        lines = SAMPLE.splitlines()
        for section in structure["sections"]:
            for item in section["items"]:
                self.assertEqual(item["text"], lines[item["line"]].strip())

    def test_roundtrip(self):
        self.assertEqual(normalize(SAMPLE), normalize(render_resume(parse_resume(SAMPLE))))

    def test_item_text_drops_bullet_marker(self):
        item = find_item(parse_resume(SAMPLE), "s1.b2")
        self.assertEqual("Cut latency 30%", item_text(item))

    def test_section_headers_with_colons_and_case(self):
        structure = parse_resume("Ravi\nSkills:\nPython, SQL\nprojects\n- Chat app")
        self.assertEqual(["SKILLS", "PROJECTS"], [s["title"] for s in structure["sections"]])

    def test_no_known_sections_keeps_everything_in_header(self):
        structure = parse_resume("Just a name\nand a line")
        self.assertEqual([], structure["sections"])
        self.assertEqual(normalize("Just a name\nand a line"), normalize(render_resume(structure)))
