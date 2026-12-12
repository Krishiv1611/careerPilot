import hashlib
import re
from unicodedata import normalize


LEVEL_NOISE = re.compile(r"\b(?:iii|ii|i|new[ -]grad|2025|2026)\b", re.IGNORECASE)


def _words(value: str) -> str:
    return " ".join(re.findall(r"\w+", normalize("NFKC", value).casefold()))


def fingerprint(company: str, title: str, location: str | None) -> str:
    title = LEVEL_NOISE.sub(" ", _words(title))
    place = re.split(r"[,·;/|]", location or "", maxsplit=1)[0]
    identity = "\x1f".join((_words(company), _words(title), _words(place)))
    return hashlib.sha1(identity.encode("utf-8")).hexdigest()
