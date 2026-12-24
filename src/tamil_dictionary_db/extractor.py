"""Turn a wiki page into a flat record holding whatever the page provides."""

import html
import re
from collections import Counter
from dataclasses import dataclass, field

from .layout import COMMENT

TAMIL = re.compile(r"[\u0b80-\u0bff]")
LATIN = re.compile(r"[A-Za-z]")

NOUN, VERB, ADJECTIVE, ADVERB, PARTICLE = (
    "பெயர்ச்சொல்",
    "வினைச்சொல்",
    "உரிச்சொல்",
    "வினையுரிச்சொல்",
    "இடைச்சொல்",
)
_POS_NAMES = {
    NOUN: ("பெ", "பெ2", "பெயர்", "பெயர்ச்சொல்", "பெயர்ச்சொற்கள்", "பெயர்ச் சொல்", "பெ."),
    VERB: ("வி", "வினை", "வினைச்சொல்", "வினைச்சொற்கள்", "வினைசொல்", "வினைச் சொல்", "வி."),
    ADJECTIVE: ("உரி", "உரிச்சொல்", "உரிச்சொற்கள்", "உ", "பெயரடை"),
    ADVERB: ("வினையுரிச்சொல்", "வினையுரிச்சொற்கள்", "வினையடை"),
    PARTICLE: ("இடைச்சொல்", "இடைச்சொற்கள்"),
}
POS = {name: pos for pos, names in _POS_NAMES.items() for name in names}

_ENGLISH = {"ஆங்கிலம்", "ஆங்கி", "ஆங்", "ஆங்.", "ஆங்கில"}
_OTHER_LANGUAGES = set(
    "பிரா பிரான்சியம் பிரெஞ்சு இந்தி இந் எசு எசுப்பானியம் தெலு தெலுங்கு இடா இடாய்ச்சு செருமன் கன் கன்னடம் "
    "மலை மலையாளம் மலையா உருசி உருசியம் அரபி அரபு இத்தா இத்தாலியம் இலத்தீன் வங்காளி வங் மராத்தி மரா "
    "சமசுகிருதம் சமற்கிருதம் வடமொழி சிங்களம் சிங் சீனம் யப்பானியம் சப்பானியம் கொரியம் உருது குசராத்தி "
    "பஞ்சாபி டச்சு போர்த்துகீசியம் போர்த்து கிரேக்கம் துளு நெதர்லாந்தியம் மலாய்".split()
)
_USAGE = {
    "எ. கா.", "எ.கா", "எ.கா.", "எ. கா", "எ.க", "எடுத்துக்காட்டு", "எடுத்துக்காட்டுகள்", "எ-கா",
}  # fmt: skip
_OTHER_LABELS = {
    "ஒலிப்பு", "ஒத்த சொற்கள்", "சொல்வளம்", "பயன்பாடு", "மேற்கோள்கள்", "மேற்கோள்", "ஆதாரங்கள்", "ஆதாரம்",
    "உசாத்துணை", "தொடர்புடைய சொற்கள்", "இலக்கியமை", "இலக்கணமை",
}  # fmt: skip
_PAGENAME = {"PAGENAME", "pagename", "Pagename"}

# Private markers put in place of wikitext before the text is split into lines.
_EN, _OTHER, _EXAMPLE = "\x02", "\x03", "\x04"
_SECTION = "\x00"

_LINK = re.compile(r"\[\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]")
_FILE = re.compile(
    r"\[\[\s*:?\s*(?:படிமம்|file|image|கோப்பு)\s*:(?:[^\[\]]|\[\[[^\[\]]*\]\])*\]\]", re.I
)
_CATEGORY = re.compile(r"\[\[\s*(?:பகுப்பு|category)\s*:\s*([^\[\]|]*)(?:\|[^\[\]]*)?\]\]", re.I)
_EXTERNAL = re.compile(r"\[(?:https?:)?//[^\s\]]+\s*([^\]]*)\]")
_INNER_TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")
_HEADING = re.compile(r"^[ \t]*(=+)[ \t]*(.*?)[ \t]*=+[ \t]*$", re.M)
_LABEL = re.compile(
    r"^[ \t]*(?:'''''|'''|''|<u>|<b>|<big>)+[ \t]*([^'<>\n]{2,40}?)[ \t]*:?[ \t]*"
    r"(?:'''''|'''|''|</u>|</b>|</big>)+[ \t]*:?[ \t]*",
    re.M,
)
_PLAIN_LABEL = re.compile(r"^[ \t]*(பொருள்|விளக்கம்|மொழிபெயர்ப்பு(?:கள்)?)[ \t]*:[ \t]*", re.M)
_TABLE = re.compile(r"\{\|.*?(?:\|\}|\Z)", re.S)
_DROP = re.compile(
    r"<(ref|gallery|math|table|nowiki)\b[^>/]*>.*?</\1\s*>|<ref\b[^>]*/>", re.S | re.I
)
_PREFIX = re.compile(r"^[ \t]*([#*:;]*)[ \t]*(.*)$")
_ROMANIZED = re.compile(r"[āīūēōṇṭṣḷṟṉṅñḻṛśḍṃṁĀĪŪĒŌṆṬṢḶ]")


@dataclass
class Record:
    word: str
    pos: list[str] = field(default_factory=list)
    meaning: list[str] = field(default_factory=list)
    explanation: list[str] = field(default_factory=list)
    english: list[str] = field(default_factory=list)

    @property
    def usable(self) -> bool:
        return bool(self.meaning or self.explanation or self.english)


def _section(name: str) -> str | None:
    """Map a heading, template or label name to a section."""
    name = name.strip(" :'={}()[].\t")
    if name in ("பொருள்", "பொருள்கள்", "பொருட்கள்", "சொற்பொருள்"):
        return "meaning"
    if name in ("விளக்கம்", "சொல் விளக்கம்", "விளக்கங்கள்"):
        return "explanation"
    if re.search(r"மொழி\W?\s?ப?்?பெயர்ப்", name) and "சேர்" not in name:
        return "english" if "ஆங்கில" in name else "translation"
    return None


def _template(match: re.Match[str], word: str, unknown: Counter[str]) -> str:
    parts = [p.strip() for p in match[1].split("|")]
    name = parts[0].strip("\u200e\u200f ")
    argument = parts[1] if len(parts) > 1 else ""
    if name in _PAGENAME:
        return word
    if section := _section(name):
        return f"\n{_SECTION}{section}\n"
    if name == "=தமி=" or name == "மொழி":
        code = "ta" if name == "=தமி=" or argument in ("ta", "தமிழ்") else argument
        return f"\n{_SECTION}language:{code}\n"
    if name == "சிறு-மொழி":
        return f"\n{_EN if argument == 'en' else _OTHER}\n"
    base = name.removesuffix("-பகுப்பு")
    if base in POS:
        return f" {_SECTION}pos:{POS[base]}{_SECTION} "
    if name in _ENGLISH:
        return _EN
    if name in _OTHER_LANGUAGES:
        return _OTHER
    if name in _USAGE:
        return _EXAMPLE
    if name in ("சிறியது", "சாம்பல்நிறமூட்டி", "ஒலிப்பு நிறம்", "small", "big", "nowrap", "lang"):
        return parts[-1] if len(parts) > 1 else ""
    if re.match(
        r"பயன்பாடு|வரியமை|இலக்கியமை|இலக்கணமை|சொல்\s?வள|ஆதா|தமிழ்-?\s?ஆதா|நீலஅடிக்கோடு"
        r"|ஒலிக்கோப்பு|மொழிபெயர்ப்புகளை|பெயர்ப்பு-மேல்|விக்கி|சொல்நீட்சி|தமிழில் விளக்கவும்",
        name,
    ):
        keep = name.startswith(("மொழிபெயர்ப்புகளை", "பெயர்ப்பு-மேல்", "ஒலிக்கோப்பு", "விக்கி", "தமிழில்"))
        return "" if keep else f"\n{_SECTION}other\n"
    if name == "ஒலிப்பு":
        return ""
    if name == "அ":
        return "(அ)"
    unknown[name[:60]] += 1
    return ""


def _heading(match: re.Match[str]) -> str:
    raw = match[2]
    if _SECTION in raw or _EN in raw or _OTHER in raw:
        # The heading wraps a template that already produced its marker.
        return f"\n{raw}\n" if _SECTION + "pos:" not in raw else f"\n{_SECTION}meaning\n{raw}\n"
    name = _LINK.sub(r"\1", raw).strip(" :'{}()[]=.\t")
    if section := _section(name):
        return f"\n{_SECTION}{section}\n"
    if name in POS:
        return f"\n{_SECTION}meaning\n{_SECTION}pos:{POS[name]}{_SECTION}\n"
    if name == "தமிழ்":
        return f"\n{_SECTION}language:ta\n"
    if name in _ENGLISH:
        return f"\n{_SECTION}english\n"
    if name in _OTHER_LANGUAGES:
        return f"\n{_SECTION}language:other\n"
    return f"\n{_SECTION}other\n"


def _label(match: re.Match[str]) -> str:
    name = _LINK.sub(r"\1", match[1])
    if section := _section(name):
        return f"\n{_SECTION}{section}\n"
    if name in POS:
        return f"\n{_SECTION}meaning\n{_SECTION}pos:{POS[name]}{_SECTION}\n"
    if name.strip(" :") in _OTHER_LABELS:
        return f"\n{_SECTION}other\n"
    return match[0]


def _language_link(match: re.Match[str]) -> str:
    target, _, shown = match[1].partition("|")
    names = {target.strip(), shown.strip()}
    if names & _ENGLISH:
        return _EN
    if names & _OTHER_LANGUAGES:
        return _OTHER
    if shown and target.strip() in POS:
        return f" {_SECTION}pos:{POS[target.strip()]}{_SECTION} "
    if names & _USAGE:
        return _EXAMPLE
    if target.strip() == "வாக்கியம்" and "பயன்பாடு" in shown:
        return f"\n{_SECTION}other\n"
    return match[0]


def _prepare(word: str, text: str, unknown: Counter[str]) -> str:
    text = _DROP.sub("", COMMENT.sub("", text))
    text = _CATEGORY.sub("", _FILE.sub("", text))
    # A heading made only of a template: the template supplies the marker, so drop the "=".
    text = re.sub(r"^[ \t]*=+[ \t]*(\{\{[^{}\n]*\}\})[ \t]*=*[ \t]*$", r"\1", text, flags=re.M)
    text = re.sub(r"^[ \t]*;[ \t]*([^:\n]+)$", r"'''\1'''", text, flags=re.M)
    for _ in range(6):
        text, changed = _INNER_TEMPLATE.subn(lambda m: _template(m, word, unknown), text)
        if not changed:
            break
    text = _TABLE.sub("", _FILE.sub("", text))
    text = _HEADING.sub(_heading, text)
    text = re.sub(r"^[ \t]*-{4,}", f"\n{_SECTION}other\n", text, flags=re.M)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = _LABEL.sub(_label, text)
    text = _PLAIN_LABEL.sub(lambda m: f"\n{_SECTION}{_section(m[1])}\n", text)
    text = re.sub(r"\[\[([^\[\]]*)\]\]", _language_link, text)
    return html.unescape(re.sub(r"</?[A-Za-z][^<>]*>", "", text))


def _clean(text: str) -> str:
    text = _LINK.sub(r"\1", _EXTERNAL.sub(r"\1", text))
    text = re.sub(r"'{2,}|\[\[|\]\]|\{\{|\}\}|[\x00-\x1f\u200e\u200f\ufeff]", "", text)
    text = re.sub(r"https?://\S+", "", text)
    for _ in range(2):
        text = re.sub(r"[(\[][\s.,;:\-–]*[)\]]", "", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+([,;.)])", r"\1", text)
    text = re.sub(r"\.{2,}|…", "...", text)
    text = re.sub(r"^(?:[\s\-–—=:;,.#*•]|\d{1,2}[.)]\s?)+|[\s\-–—=:;,#*]+$", "", text)
    if text.count("(") > text.count(")"):
        text = re.sub(r"\s*\([^()]*$", "", text) if text.rfind("(") > text.rfind(")") else text
    return text.strip()


def _items(lines: list[str], word: str, bare: bool) -> list[str]:
    listed: list[str] = []
    unlisted: list[str] = []
    for line in lines:
        match = _PREFIX.match(line)
        assert match is not None
        prefix, body = match[1], match[2]
        if re.match(r"[|!]|(?:file|image|படிமம்)\s*:", body, re.I):
            continue  # remains of a broken table or gallery
        if re.match(r"#+[:*]|::|\*[:*]", prefix):
            continue  # nested lines hold examples and citations
        body = re.sub(r"\(?\s*" + _EXAMPLE + ".*", "", body)
        text = _clean(re.sub(f"[{_EN}{_OTHER}]", "", body))
        text = re.sub(r"^\(தமி(?:ழ்)?\)[\s,\-–]*", "", text)
        if text.startswith(word):
            rest = text[len(word) :].strip(" ,.-–=:;")
            if not rest:
                continue
            if text[len(word) : len(word) + 1] in ",-–=:" or text[len(word) :][:2] in (
                " -",
                " –",
                " =",
                " :",
            ):
                text = rest
        if not TAMIL.search(text) or text in POS or text.strip(".()") in POS or _section(text):
            continue
        if re.fullmatch(r"\([^()]*\+[^()]*\)", text):
            continue  # word formation, not a meaning
        if re.match(r"\(?எ\.\s?கா", text):
            continue  # example written without a template
        (listed if prefix else unlisted).extend([text] if bare else _split_numbered(text))
    return _unique(listed + unlisted if bare else listed or unlisted)


_NUMBER = re.compile(r"(?<![\w.])\(?(\d{1,2})(?:\)\.?|\.)\s*(?=[^\W\d])")


def _split_numbered(text: str) -> list[str]:
    """Split "a, 2) b, 3) c". Anything but an exact 2, 3, ... sequence is left alone."""
    marks = [
        m for m in _NUMBER.finditer(text)
        if text[: m.start()].count("(") <= text[: m.start()].count(")")
    ]  # fmt: skip
    if not marks or [int(m[1]) for m in marks] != list(range(2, len(marks) + 2)):
        return [text]
    starts = [0, *(m.end() for m in marks)]
    ends = [*(m.start() for m in marks), len(text)]
    parts = [text[a:b].strip(" ,;") for a, b in zip(starts, ends, strict=True)]
    return parts if all(parts) else [text]


def _unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def _english(lines: list[str], start: bool) -> list[str]:
    """English lines of a translation section. Other languages are recognized and skipped."""
    out: list[str] = []
    english: bool | None = True if start else None
    for line in lines:
        match = _PREFIX.match(line)
        assert match is not None
        prefix, body = match[1], match[2]
        has_en, has_other = _EN in body, _OTHER in body
        plain = re.sub(r"[\s\-–(]*ஆங்கிலச்\s?சொல்\)?$", "", _clean(body))
        plain = re.sub(r"\s*காண்க.*$", "", plain)
        if "ஒலிப்பு" in plain or re.match(r"(?:file|image|படிமம்)\s*:", plain, re.I):
            continue
        label = re.match(r"([\u0b80-\u0bff][\u0b80-\u0bff .]*?)\s*(?:[:\-–—]|$)", plain)
        labelled = False
        if has_en and not has_other:
            labelled = True
        elif has_other and has_en:
            # Several languages on one line: keep the part up to the next label.
            after = body[body.index(_EN) + 1 :]
            before_other = body.index(_EN) < body.index(_OTHER)
            plain = _clean(after.split(_OTHER)[0]) if before_other else ""
        elif has_other:
            english = (
                False
                if not LATIN.search(plain) or body.lstrip("( ").startswith(_OTHER)
                else english
            )
            continue
        elif label:
            name = label[1].strip()
            if name in _ENGLISH:
                has_en = labelled = True
                plain = _clean(plain[label.end() :])
            elif prefix or label.end() == len(plain):
                if not LATIN.search(plain):
                    english = False if name in _OTHER_LANGUAGES else english
                    continue
                if "உச்சரிப்பு" in name or name in _OTHER_LANGUAGES:
                    continue
        if has_en:
            english = True
        if english is False or not LATIN.search(plain):
            continue
        if labelled and _ROMANIZED.search(plain) and len(plain.split()) <= 3:
            continue  # pronunciation of the Tamil word
        if re.fullmatch(r"(?:in)?transitive(?: verb)?\.?|noun\.?|verb\.?", plain, re.I):
            continue  # grammar label
        if "உச்சரிப்பு" in plain or len(TAMIL.findall(plain)) > len(LATIN.findall(plain)):
            continue
        out.extend(_split_numbered(plain))
    return _unique(out)


def extract(word: str, text: str, unknown: Counter[str] | None = None) -> Record:
    prepared = _prepare(word, text, Counter() if unknown is None else unknown)
    record = Record(word)
    sections: dict[str, list[str]] = {}
    current, foreign = "lead", False
    translations: list[tuple[bool, list[str]]] = []
    for line in prepared.split("\n"):
        marker = re.fullmatch(
            _SECTION + r"(meaning|explanation|translation|english|other)\s*", line.strip(" ")
        )
        language = re.match(_SECTION + r"language:(\S*)", line.strip())
        if language:
            code = language[1]
            foreign = code not in ("ta", "en")
            # A Tamil-script word cannot be an English entry: treat the mark as a mistake.
            current = "lead"
            continue
        if marker:
            current = marker[1]
            if current in ("translation", "english"):
                translations.append((current == "english", []))
            continue
        if foreign:
            continue
        for pos in re.findall(_SECTION + r"pos:([^\x00]+)" + _SECTION, line):
            if pos not in record.pos:
                record.pos.append(pos)
        line = re.sub(_SECTION + r"[^\x00]*" + _SECTION, "", line)
        if not line.strip(" #*:;"):
            continue
        if current in ("translation", "english"):
            translations[-1][1].append(line)
        elif line.strip() == _EN:
            current = "translation"  # a language label with no translation heading
            translations.append((True, []))
        else:
            sections.setdefault(current, []).append(line)

    record.meaning = _items(sections.get("meaning", []), word, bare=False)
    if not record.meaning:
        lead = [x for x in sections.get("lead", []) if x.lstrip().startswith("#")]
        record.meaning = _items(lead, word, bare=False)
    record.explanation = _items(sections.get("explanation", []), word, bare=True)
    record.english = _unique([x for start, lines in translations for x in _english(lines, start)])
    if not record.usable:
        # Pages holding nothing but a linked English term.
        lines = [_clean(re.sub(f"[{_EN}{_OTHER}]", "", x)) for x in sections.get("lead", [])]
        record.english = _unique([x for x in lines if LATIN.search(x) and not TAMIL.search(x)])
    if not record.pos:
        for category in _CATEGORY.findall(text):
            name = category.strip().split("-")[-1]
            if name in POS and POS[name] not in record.pos:
                record.pos.append(POS[name])
    return record
