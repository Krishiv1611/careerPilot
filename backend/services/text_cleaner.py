# services/text_cleaner.py

import re
import unicodedata


# Leading glyphs that mark a list item; normalized to "- " so every downstream
# parser sees one bullet marker. A dash in the middle of a line is left alone.
_LEADING_BULLET = re.compile(r"^[•▪●◦‣∙·–—■►➢*-]\s+")


class TextCleaner:
    """Normalize resume and job description text without losing characters.

    Unicode is preserved (₹, accents, Indic scripts, typographic punctuation).
    """

    @staticmethod
    def normalize_unicode(text: str) -> str:
        """Compose characters (NFC) so 'e' + combining accent becomes 'é'."""
        return unicodedata.normalize("NFC", text)

    @staticmethod
    def normalize_bullet(line: str) -> str:
        return _LEADING_BULLET.sub("- ", line)

    @staticmethod
    def remove_multiple_spaces(text: str) -> str:
        """Collapse repeated spaces per line and drop blank lines."""
        lines = []
        for line in text.splitlines():
            clean_line = re.sub(r"[ \t ]+", " ", line).strip()
            if clean_line:
                lines.append(TextCleaner.normalize_bullet(clean_line))
        return "\n".join(lines)

    @staticmethod
    def clean_text(text: str) -> str:
        if not text:
            return ""
        text = TextCleaner.normalize_unicode(text)
        return TextCleaner.remove_multiple_spaces(text)
