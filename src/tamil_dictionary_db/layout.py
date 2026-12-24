"""Classify the language evidence and layout of a page. No definitions are extracted here."""

import re

COMMENT = re.compile(r"<!--.*?-->", re.S)
TEMPLATE = re.compile(r"\{\{\s*([^{}|\n]+?)\s*(?=[|}])")
HEADING = re.compile(r"^(=+)[ \t]*(.+?)[ \t]*\1[ \t]*$", re.M)
TAMIL_TITLE = re.compile(r"[\u0b80-\u0bff\u200c\u200d\s\-]+")

_EXPLICIT = re.compile(
    r"\{\{\s*=\s*தமி\w*\s*=\s*\}\}|\{\{\s*மொழி\s*\|\s*ta\s*\}\}|^=+[ \t]*தமிழ்[ \t]*=+", re.M
)
_LANGUAGE_TEMPLATE = re.compile(
    r"\{\{\s*(?:[^{}|\n]+-பகுப்பு|ஆதாரங்கள்-மொழி)\s*\|\s*ta\s*[|}]"
    r"|\{\{\s*(?:ஒலிக்கோப்பு-தமிழ்|தமிழ்-ஆதா|தமிழ்ஆதாரங்கள்)\s*[|}]"
)
_CATEGORY = re.compile(r"\[\[\s*(?:பகுப்பு|category)\s*:\s*தமிழ்", re.I)
_OTHER_LANGUAGE = re.compile(r"\{\{\s*மொழி\s*\|\s*(?!ta\s*\}\})[\w-]+\s*\}\}")
_MEANING_HEADING = re.compile(r"^=+[ \t]*பொருள்[ \t]*:?[ \t]*=+", re.M)
_MEANING_TEMPLATE = re.compile(r"\{\{\s*பொருள்\s*[|}]")
_POS = re.compile(r"^=+[^=\n]*(?:பெயர்ச்சொ|வினைச்சொ|உரிச்சொ|இடைச்சொ)|\{\{\s*(?:பெ|வி)\d*\s*\}\}", re.M)


def language_evidence(title: str, text: str) -> str | None:
    """Strongest evidence that the page has a Tamil entry, or None."""
    text = COMMENT.sub("", text)
    if _EXPLICIT.search(text):
        return "explicit"
    if not TAMIL_TITLE.fullmatch(title):
        return None
    if _LANGUAGE_TEMPLATE.search(text):
        return "template"
    if _CATEGORY.search(text):
        return "category"
    return "other-language" if _OTHER_LANGUAGE.search(text) else "title-only"


def layout(text: str) -> str:
    """How the page marks its meaning section."""
    text = COMMENT.sub("", text)
    if _MEANING_HEADING.search(text):
        return "meaning-heading"
    if _MEANING_TEMPLATE.search(text):
        return "meaning-template"
    return "pos-only" if _POS.search(text) else "unstructured"
