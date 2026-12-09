# services/text_cleaner.py

import re
import unicodedata


class TextCleaner:
    """
    Utility class for cleaning and normalizing resume and job description text.
    Used by ResumeExtractorAgent, JDAnalyzerAgent, SkillMappingAgent, etc.
    """

    @staticmethod
    def normalize_unicode(text: str) -> str:
        """Normalize unicode characters to standard forms."""
        return unicodedata.normalize("NFKD", text)

    @staticmethod
    def remove_multiple_spaces(text: str) -> str:
        """Clean repeated spaces while preserving resume line structure."""
        lines = []
        for line in text.splitlines():
            clean_line = re.sub(r'[ \t]+', ' ', line).strip()
            if clean_line:
                lines.append(clean_line)
        return "\n".join(lines)

    @staticmethod
    def remove_non_ascii(text: str) -> str:
        """Remove weird unicode symbols but preserve useful punctuation."""
        return re.sub(r'[^\x00-\x7F]+', ' ', text)

    @staticmethod
    def clean_text(text: str) -> str:
        """
        Full cleaning pipeline:
        - lowercase optional (disabled because resumes need case)
        - unicode normalization
        - remove non-ascii
        - collapse repeated spaces without removing section breaks
        - trim spaces
        """
        if not text:
            return ""

        text = TextCleaner.normalize_unicode(text)
        text = TextCleaner.remove_non_ascii(text)
        text = TextCleaner.remove_multiple_spaces(text)

        return text
