"""A resume as header + sections + items with stable ids.

Ids are positional (`s<section>.b<item>`), so identical text always yields
identical ids. Each item keeps its index into `text.splitlines()` so changes can
be expressed in the line-based shape the review flow already applies.
"""
import re

from services.resume_text_signals import BULLET_MARKER


KNOWN_SECTION_HEADERS = [
    "EDUCATION",
    "TECHNICAL SKILLS",
    "SKILLS & ABILITIES",
    "SKILLS",
    "EXPERIENCE",
    "WORK EXPERIENCE",
    "PROFESSIONAL EXPERIENCE",
    "PROJECTS",
    "PERSONAL PROJECTS",
    "LEADERSHIP",
    "CERTIFICATIONS",
    "AWARDS",
    "PUBLICATIONS",
    "SUMMARY",
    "PROFESSIONAL SUMMARY",
]
_HEADERS = set(KNOWN_SECTION_HEADERS)
_HEADING_PREFIX = re.compile(r"^#+\s*")


def section_title(line: str) -> str | None:
    """Return the canonical section name if `line` is a known section header."""
    normalized = _HEADING_PREFIX.sub("", line.strip()).rstrip(":").strip().upper()
    return normalized if normalized in _HEADERS else None


def parse_resume(text: str) -> dict:
    header: list[str] = []
    sections: list[dict] = []
    for index, raw in enumerate(text.splitlines()):
        line = raw.strip()
        if not line:
            continue
        title = section_title(line)
        if title:
            sections.append({"id": f"s{len(sections) + 1}", "title": title, "heading": line,
                             "line": index, "items": []})
        elif sections:
            section = sections[-1]
            section["items"].append({
                "id": f"{section['id']}.b{len(section['items']) + 1}",
                "text": line,
                "kind": "bullet" if BULLET_MARKER.match(line) else "line",
                "line": index,
            })
        else:
            header.append(line)
    return {"header": header, "sections": sections}


def render_resume(structure: dict) -> str:
    lines = list(structure["header"])
    for section in structure["sections"]:
        lines.append(section.get("heading") or section["title"])
        lines.extend(item["text"] for item in section["items"])
    return "\n".join(lines)


def find_item(structure: dict, item_id: str) -> dict | None:
    for section in structure["sections"]:
        for item in section["items"]:
            if item["id"] == item_id:
                return item
    return None


def item_text(item: dict) -> str:
    """Item text without its bullet marker."""
    return BULLET_MARKER.sub("", item["text"]).strip()


def bullet_prefix(item: dict) -> str:
    match = BULLET_MARKER.match(item["text"])
    return match.group(0).lstrip() if match else ""
