"""Find pages whose text comes from a source we may not have permission to republish.

See docs/sources.md. Links that only support an unpublished section, such as a usage example, do not
count.
"""

import re
from urllib.parse import urlsplit

from .extractor import extract
from .layout import COMMENT

SIDDHA = "Siddha medical dictionary"
GLOSSARY = "modern dictionary or glossary"
WEBSITE = "website"

_TEMPLATE = re.compile(r"\{\{\s*([^{}|\n]+?)\s*(?=[|}])")
_CATEGORY = re.compile(r"\[\[\s*(?:பகுப்பு|category)\s*:\s*([^\]|]+)", re.I)
_URL = re.compile(r"https?://[^\s\]|<>}]+")
_REF = re.compile(r"<ref\b[^>/]*>(.*?)</ref\s*>", re.S | re.I)
_EXTERNAL = re.compile(r"\[(https?://[^\s\]]+)[^\]]*\]")
_ARCHIVED = re.compile(r"web\.archive\.org/web/[^/]+/(?:https?://)?(.+)")
_FREE = re.compile(
    r"(?:^|\.)(?:wikipedia|wiktionary|wikimedia|wikisource|wikidata|wikibooks|wikiquote)\.org$"
    r"|(?:^|\.)uchicago\.edu$"  # hosts the Madras Lexicon and other old dictionaries
)


def restricted_source(title: str, text: str) -> str | None:
    """Name the kind of restricted source the published text relies on, if any."""
    text = COMMENT.sub("", text)
    templates = [name.replace(" ", "") for name in _TEMPLATE.findall(text)]
    if any(name.startswith("சித்தமருத்துவஅகராதி") for name in templates):
        return SIDDHA
    if any("நிகண்டியம் திட்ட" in name for name in _CATEGORY.findall(text)):
        return SIDDHA
    if "கடற்கரைப் பரதவர்" in text or any(
        name == "கழகஅகராதி" or re.search("கிரியா|வெற்றிலை|கைவினை", name) for name in templates
    ):
        return GLOSSARY
    urls = _published_links(title, text)
    if any("uchicago.edu" in url and "crea" in url or "crea.in" in url for url in urls):
        return GLOSSARY
    return WEBSITE if any(not _FREE.search(_host(url)) for url in urls) else None


def _host(url: str) -> str:
    if archived := _ARCHIVED.search(url):
        url = "http://" + archived[1]
    return urlsplit(url).netloc.lower().split(":")[0]


def _published_links(title: str, text: str) -> list[str]:
    """Links that sit inside a meaning, explanation or English translation."""
    if "http" not in text:
        return []
    urls: list[str] = []

    def mark(url: str) -> str:
        urls.append(url)
        return f" தTOK{len(urls) - 1}KOT "  # looks like content, so extraction keeps it

    text = _REF.sub(lambda m: "".join(mark(url) for url in _URL.findall(m[1])), text)
    text = _EXTERNAL.sub(lambda m: mark(m[1]), text)
    text = _URL.sub(lambda m: mark(m[0]), text)
    record = extract(title, text)
    published = " ".join(record.meaning + record.explanation + record.english)
    return [urls[int(i)] for i in re.findall(r"TOK(\d+)KOT", published)]
