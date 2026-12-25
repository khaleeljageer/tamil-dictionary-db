import pytest

from tamil_dictionary_db.sources import GLOSSARY, SIDDHA, WEBSITE, restricted_source

PAGE = "{{{{பொருள்}}}}\n# ஒன்று {}\n{{{{பயன்பாடு}}}}\n# வாக்கியம் {}\n"
SITE = "[http://www.example.com/a ஒரு தளம்]"


@pytest.mark.parametrize(
    ("meaning", "usage", "expected"),
    [
        ("", "", None),
        (SITE, "", WEBSITE),
        (f"<ref>{SITE}</ref>", "", WEBSITE),
        ("[https://web.archive.org/web/2012/http://example.com/ தளம்]", "", WEBSITE),
        ("", SITE, None),
        ("<!-- http://example.com -->", "", None),
        ("[https://ta.wikipedia.org/wiki/x விக்கி]", "", None),
        ("[https://dsal.uchicago.edu/cgi-bin/app/tamil-lex_query.py?qs=x அகராதி]", "", None),
        ("[https://dsal.uchicago.edu/cgi-bin/app/crea_query.py?qs=x அகராதி]", "", GLOSSARY),
        ("{{கழக அகராதி}}", "", GLOSSARY),
        ("", "{{சித்தமருத்துவஅகராதி}}", SIDDHA),
        ("", "[[பகுப்பு:நிகண்டியம் திட்டச் சொற்கள்]]", SIDDHA),
    ],
)
def test_restricted_source(meaning, usage, expected):
    assert restricted_source("சொல்", PAGE.format(meaning, usage)) == expected
