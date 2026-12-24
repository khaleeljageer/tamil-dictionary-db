import bz2
import csv
import hashlib
import json
from pathlib import Path

import pytest

from tamil_dictionary_db import acquire
from tamil_dictionary_db.cli import main
from tamil_dictionary_db.layout import language_evidence, layout
from tamil_dictionary_db.xml_reader import DumpError, read_pages

FIXTURE = Path(__file__).parent / "fixtures" / "pages.xml"


@pytest.fixture(scope="module")
def pages():
    return {p.title: p for p in read_pages(FIXTURE)}


@pytest.mark.parametrize(
    ("title", "evidence", "kind"),
    [
        ("மரம்", "explicit", "meaning-template"),
        ("விலையாட்டி", "explicit", "meaning-template"),
        ("அகம்", "explicit", "meaning-heading"),
        ("அண்டத்தாங்கம்", "explicit", "meaning-heading"),
        ("நூல்", "title-only", "meaning-template"),
        ("வரை", None, "pos-only"),
        ("ஆச்சாரி", None, "pos-only"),
        ("பகைப்படக்கருவி", None, "meaning-heading"),
    ],
)
def test_real_pages(pages, title, evidence, kind):
    page = pages[title]
    found = language_evidence(title, page.text)
    assert found == evidence if evidence else found in {"template", "category", "title-only"}
    assert layout(page.text) == kind


def test_english_page_is_not_tamil(pages):
    assert language_evidence("tree", pages["tree"].text) is None


def test_commented_marker_is_ignored():
    assert language_evidence("abc", "<!-- {{மொழி|ta}} -->") is None


def test_other_language_marker():
    assert language_evidence("அகம்", "=={{மொழி|ml}}==") == "other-language"


def test_reader_metadata(pages):
    assert sum(p.redirect is not None for p in pages.values()) == 2
    assert all(p.page_id > 0 and p.revision_id > 0 and p.revision_time for p in pages.values())
    assert pages["மரம்"].page_id != pages["மரம்"].revision_id


def test_truncated_dump_fails(tmp_path):
    path = tmp_path / "x.xml.bz2"
    data = bz2.compress(FIXTURE.read_bytes())
    path.write_bytes(data[: len(data) // 2])
    with pytest.raises(DumpError):
        list(read_pages(path))
    assert main(["inventory", "--dump", str(path), "--out", str(tmp_path / "o")]) == 4


def test_malformed_xml_fails(tmp_path):
    path = tmp_path / "x.xml"
    path.write_text("<mediawiki><page></mediawiki>")
    with pytest.raises(DumpError):
        list(read_pages(path))


def test_inventory_is_repeatable(tmp_path):
    for name in ("a", "b"):
        assert main(["inventory", "--dump", str(FIXTURE), "--out", str(tmp_path / name)]) == 0
    for file in ("inventory.json", "review-sample.csv"):
        assert (tmp_path / "a" / file).read_bytes() == (tmp_path / "b" / file).read_bytes()
    with (tmp_path / "a" / "review-sample.csv").open(encoding="utf-8-sig") as f:
        assert len({row["page_id"] for row in csv.DictReader(f)}) == 9
    report = json.loads((tmp_path / "a" / "inventory.json").read_text("utf-8"))
    assert report["main_namespace"] == {
        "redirects": 2, "no_tamil_evidence": 1, "tamil_candidates": 9,
    }  # fmt: skip


def test_incomplete_run_is_skipped():
    assert (
        acquire.parse_status("20261201", {"jobs": {"articlesdump": {"status": "waiting"}}}) is None
    )


def test_unsafe_filename_is_rejected():
    job = {"status": "done", "files": {"../../x": {"size": 1, "sha1": "0"}}}
    with pytest.raises(acquire.AcquireError):
        acquire.parse_status("20261201", {"jobs": {"articlesdump": job}})


@pytest.mark.parametrize("good", [True, False])
def test_fetch_verifies_and_leaves_no_partial_file(tmp_path, monkeypatch, good):
    source = tmp_path / "source"
    source.write_bytes(b"dump")
    sha1 = hashlib.sha1(b"dump").hexdigest() if good else "0" * 40
    snapshot = acquire.Snapshot("20261201", "d.xml.bz2", "unused", 4, sha1)
    monkeypatch.setattr(acquire, "_open", lambda url: source.open("rb"))
    if good:
        assert acquire.fetch(snapshot, tmp_path / "c").read_bytes() == b"dump"
        assert (tmp_path / "c/20261201/snapshot.json").exists()
    else:
        with pytest.raises(acquire.AcquireError):
            acquire.fetch(snapshot, tmp_path / "c")
        assert list((tmp_path / "c/20261201").iterdir()) == []
