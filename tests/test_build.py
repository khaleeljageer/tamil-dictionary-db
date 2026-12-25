import json
import sqlite3
from pathlib import Path

import pytest

from tamil_dictionary_db.build import ValidationError, validate
from tamil_dictionary_db.cli import main
from tamil_dictionary_db.extractor import _split_numbered, extract
from tamil_dictionary_db.xml_reader import read_pages

FIXTURE = Path(__file__).parent / "fixtures" / "pages.xml"


@pytest.fixture(scope="module")
def records():
    return {p.title: extract(p.title, p.text) for p in read_pages(FIXTURE) if not p.redirect}


def test_numbered_meanings_and_translation_with_trailing_label(records):
    r = records["நூல்"]
    assert r.pos == ["பெயர்ச்சொல்"]
    assert r.meaning == [
        "பஞ்சு முதலியவற்றால் ஆன இழை", "சரடு", "புத்தகம், பனுவல்", "ஆய்வேடு", "அறிவியல்",
    ]  # fmt: skip
    assert r.english == ["thread", "yarn", "book", "treatise", "science"]


def test_only_english_is_taken_from_many_languages(records):
    r = records["மரம்"]
    assert r.english == ["tree"]
    assert len(r.meaning) == 3


def test_modern_layout(records):
    r = records["அகம்"]
    assert r.meaning[:3] == ["மனம்", "உட்புறம்", "வீடு"]
    assert r.english[:2] == ["heart,mind", "inside"]


def test_nested_citations_are_left_out(records):
    r = records["விலையாட்டி"]
    assert r.meaning == ["பண்டம் விற்பவள்; வியாபாரி"]
    assert r.explanation == ["விலையாட்டி = விலை + ஆட்டி"] or r.explanation == ["விலை + ஆட்டி"]


def test_unlisted_meaning(records):
    assert records["அண்டத்தாங்கம்"].meaning == ["பெருங்குறிஞ்சான்"]
    assert records["பகைப்படக்கருவி"].meaning == ["புகைப்படம் எடுப்பதற்கான கருவி"]


def test_placeholders_are_not_content(records):
    r = records["செரையா"]
    assert r.meaning == [] and r.explanation == []
    assert r.english == ["mullet, dussumier’s (liza dussumieri)"]


def test_pos_heading_starts_meaning(records):
    r = records["வரை"]
    assert "வினைச்சொல்" in r.pos
    assert r.meaning[:3] == ["கோடு.", "எல்லை", "கரை (வரம்பு)"]


def test_semicolon_labels():
    r = extract("அக்கரன்", ";பொருள்\n# [[கடவுள்]]\n;மொழிபெயர்ப்புகள்\n{{சிறியது|ஆங்கிலம்}}\n# God\n"
                "{{சிறியது|இந்தி}}\n# x")  # fmt: skip
    assert (r.meaning, r.english) == (["கடவுள்"], ["God"])


def test_meaning_directly_under_language_heading():
    assert extract("கு.க", "=={{மொழி|ta}}==\n#[[குடியரசுக் கட்சி]] என்பதன் சுருக்கம்").meaning


def test_pronunciation_and_cross_references_are_not_english():
    text = "{{பொருள்}}\n# ஒன்று\n==மொழிபெயர்ப்பு==\n{{ஆங்கிலம்}} - utavutal (ஒலிப்பு)\n:*To help காண்க: உதவி"
    assert extract("உதவுதல்", text).english == ["To help"]


def test_plain_examples_and_grammar_labels_are_left_out():
    text = (
        "{{பொருள்}}\n# • மூட்டை\n# எ.கா. பொற்கிழி\n{{மொழிபெயர்ப்பு}}\n{{ஆங்கி}}\n# Transitive verb\n# tear"
    )
    r = extract("கிழி", text)
    assert (r.meaning, r.english) == (["மூட்டை"], ["tear"])


@pytest.mark.parametrize(
    "text",
    [
        "அணுவெண் 28. இத்தனிமம் திடம்",
        "மருந்து (தைல. 2. உரை)",
        "two kinds, viz., 1) one, 2) two",
        "a, 3) b",
    ],
)
def test_other_numbers_are_not_split(text):
    assert _split_numbered(text) == [text]


def test_foreign_section_is_ignored():
    r = extract("மல", "=={{மொழி|ta}}==\n==பொருள்==\n# ஒன்று\n=={{மொழி|ml}}==\n==பொருள்==\n# இரண்டு")
    assert r.meaning == ["ஒன்று"]


def test_empty_page_is_not_usable():
    assert not extract("சொல்", "{{பொருள்}}\n:*...\n{{மொழிபெயர்ப்பு}}\n#...").usable


def test_build_outputs(tmp_path):
    for name in ("a", "b"):
        assert main(["build", "--dump", str(FIXTURE), "--out", str(tmp_path / name)]) == 0
    files = sorted(p.name for p in (tmp_path / "a").iterdir())
    assert files == [
        "report.json", "review.csv", "skipped.csv",
        "tamil-dictionary.jsonl", "tamil-dictionary.sqlite",
    ]  # fmt: skip
    for file in files:
        assert (tmp_path / "a" / file).read_bytes() == (tmp_path / "b" / file).read_bytes()
    lines = (tmp_path / "a/tamil-dictionary.jsonl").read_text("utf-8").splitlines()
    assert len(lines) == 7
    skipped = (tmp_path / "a/skipped.csv").read_text("utf-8-sig")
    assert "held back: Siddha medical dictionary,அண்டத்தாங்கம்" in skipped
    assert skipped.count("held back") == 2
    assert not any(json.loads(line)["word"] == "அண்டத்தாங்கம்" for line in lines)
    assert all("tree" != json.loads(line)["word"] for line in lines)
    db = sqlite3.connect(tmp_path / "a/tamil-dictionary.sqlite")
    english, explanation = db.execute(
        "SELECT english, explanation FROM dictionary WHERE word = 'செரையா'"
    ).fetchone()
    assert english and explanation is None
    plan = db.execute("EXPLAIN QUERY PLAN SELECT * FROM dictionary WHERE word = 'நூல்'").fetchone()
    assert "USING INDEX" in plan[3]
    db.execute("UPDATE dictionary SET english = 'x' WHERE word = 'செரையா'")
    db.commit()
    db.close()
    with pytest.raises(ValidationError):
        validate(tmp_path / "a/tamil-dictionary.jsonl", tmp_path / "a/tamil-dictionary.sqlite")
