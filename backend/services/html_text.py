"""Convert job-board HTML into readable text that keeps its structure.

List items become "- " lines and block elements become line breaks, so the
requirement parsers downstream still see "Requirements:" followed by bullets.
"""
import html
from html.parser import HTMLParser
import re


_BLOCK_TAGS = {"p", "div", "br", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "tr", "section", "article", "header", "footer"}
_SKIP_TAGS = {"script", "style", "noscript", "template"}


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP_TAGS:
            self._skip_depth += 1
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_startendtag(self, tag, attrs):
        if tag == "br":
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in _SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
        elif tag in _BLOCK_TAGS or tag == "li":
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip_depth:
            self.parts.append(data)


def html_to_text(markup: str) -> str:
    if not markup:
        return ""
    # Some boards (Greenhouse) return HTML that is itself entity-escaped.
    unescaped = html.unescape(markup) if "&lt;" in markup else markup
    parser = _TextExtractor()
    parser.feed(unescaped)
    parser.close()
    lines = []
    for line in "".join(parser.parts).splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if line and line != "-":
            lines.append(line)
    return "\n".join(lines)
