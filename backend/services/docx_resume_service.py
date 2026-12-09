from copy import deepcopy
from difflib import SequenceMatcher
from io import BytesIO
import re


_GLYPH = re.compile(r"^([•▪●◦‣∙·–—■►➢*])\s+")
_CLEAN_MARKER = re.compile(r"^-\s+")


def extract_docx_text(content):
    from docx import Document

    document = Document(BytesIO(content))
    return "\n".join(
        paragraph.text.strip()
        for paragraph in _all_paragraphs(document)
        if paragraph.text.strip()
    )


def create_tailored_docx(original_path, base_text, approved_text):
    """Apply approved line changes to the original DOCX, keeping its formatting.

    Lines are aligned by diff, not position: unchanged paragraphs are never
    touched, replaced lines keep their paragraph's style, removed lines delete
    their paragraph, moved lines carry their original paragraph with them, and
    new lines clone the style of the paragraph they follow.
    """
    from docx import Document
    from docx.text.paragraph import Paragraph

    document = Document(original_path)
    paragraphs = [paragraph for paragraph in _all_paragraphs(document) if paragraph.text.strip()]
    base_lines = [line.strip() for line in base_text.splitlines() if line.strip()]
    approved_lines = [line.strip() for line in approved_text.splitlines() if line.strip()]
    if len(paragraphs) != len(base_lines):
        raise ValueError("The stored DOCX no longer matches this resume version.")

    # Final document order: each entry is an existing paragraph to keep in place,
    # or ("new", approved_line) to be filled from a removed paragraph or a clone.
    final = []
    removed = []
    matcher = SequenceMatcher(a=base_lines, b=approved_lines, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            final.extend(paragraphs[i1:i2])
            continue
        if tag == "replace":
            for offset in range(min(i2 - i1, j2 - j1)):
                paragraph = paragraphs[i1 + offset]
                _write(paragraph, approved_lines[j1 + offset])
                final.append(paragraph)
            removed.extend(paragraphs[i1 + (j2 - j1):i2])
            final.extend(("new", line) for line in approved_lines[j1 + (i2 - i1):j2])
        elif tag == "delete":
            removed.extend(paragraphs[i1:i2])
        elif tag == "insert":
            final.extend(("new", line) for line in approved_lines[j1:j2])

    if not paragraphs:
        for line in approved_lines:
            document.add_paragraph(line)
        buffer = BytesIO()
        document.save(buffer)
        buffer.seek(0)
        return buffer

    pool = {}
    for paragraph in removed:
        pool.setdefault(_normalize(paragraph.text), []).append(paragraph)

    placed = []
    for position, entry in enumerate(final):
        if not isinstance(entry, tuple):
            placed.append(entry)
            continue
        line = entry[1]
        reused = pool.get(_normalize(line))
        if reused:
            paragraph = reused.pop(0)
        else:
            neighbor = placed[-1] if placed else next(p for p in final[position:] if not isinstance(p, tuple))
            paragraph = Paragraph(deepcopy(neighbor._p), neighbor._parent)
            _write(paragraph, line)
        if placed:
            placed[-1]._p.addnext(paragraph._p)
        else:
            following = next(p for p in final[position + 1:] if not isinstance(p, tuple))
            following._p.addprevious(paragraph._p)
        placed.append(paragraph)

    used = {id(paragraph._p) for paragraph in placed}
    for paragraph in removed:
        if id(paragraph._p) not in used and paragraph._p.getparent() is not None:
            paragraph._p.getparent().remove(paragraph._p)

    buffer = BytesIO()
    document.save(buffer)
    buffer.seek(0)
    return buffer


def _normalize(text):
    return _CLEAN_MARKER.sub("", _GLYPH.sub("", text.strip())).strip()


def _write(paragraph, approved_line):
    """Write cleaned text into a paragraph, keeping the paragraph's own bullet glyph."""
    glyph = _GLYPH.match(paragraph.text.strip())
    text = _CLEAN_MARKER.sub("", approved_line) if not paragraph.text.strip().startswith("-") else approved_line
    if glyph:
        text = f"{glyph.group(1)} {_GLYPH.sub('', text)}"
    _replace_paragraph_text(paragraph, text)


def _all_paragraphs(document):
    for paragraph in document.paragraphs:
        yield paragraph

    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    yield paragraph


def _replace_paragraph_text(paragraph, text):
    if paragraph.runs:
        paragraph.runs[0].text = text
        for run in paragraph.runs[1:]:
            run.text = ""
    else:
        paragraph.text = text
