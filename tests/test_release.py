import copy
import gzip
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from tamil_dictionary_db.build import ValidationError, build
from tamil_dictionary_db.cli import main
from tamil_dictionary_db.release import compare, package

FIXTURE = Path(__file__).parent / "fixtures" / "pages.xml"
COUNTS = {
    "words": 1000,
    "words_with": {"meaning": 900},
    "items": {"meaning": 2000},
    "words_by_layout": {"big": 1000, "small": 10},
}


@pytest.fixture
def built(tmp_path):
    dump = tmp_path / "tawiktionary-20261201-pages-articles.xml"
    shutil.copy(FIXTURE, dump)
    build(dump, tmp_path / "build")
    return tmp_path / "build", dump


def test_package(built, tmp_path):
    folder, dump = built
    for name in ("a", "b"):
        args = ["package", "--input", folder, "--dump", dump, "--out", tmp_path / name]
        assert main([str(x) for x in [*args, "--revision", "2", "--commit", "abc"]]) == 0
    names = {p.name for p in (tmp_path / "a").iterdir()}
    assert names == {
        "tamil-dictionary.sqlite.gz", "tamil-dictionary.jsonl.gz", "manifest.json", "SHA256SUMS",
        "DATA_CARD.md", "quality-report.json",
    }  # fmt: skip
    for name in names:
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()
    manifest = json.loads((tmp_path / "a/manifest.json").read_text("utf-8"))
    assert manifest["dataset_version"] == "20261201-r2"
    assert manifest["source"]["dump_url"].endswith(f"/tawiktionary/20261201/{dump.name}")
    assert manifest["source"]["dump_sha256"] == hashlib.sha256(dump.read_bytes()).hexdigest()
    for item in manifest["files"]:
        data = (tmp_path / "a" / item["name"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == item["sha256"]
        assert hashlib.sha256(gzip.decompress(data)).hexdigest() == item["uncompressed_sha256"]
    sums = dict(
        reversed(line.split("  ")) for line in (tmp_path / "a/SHA256SUMS").read_text().splitlines()
    )
    assert sums.keys() == names - {"SHA256SUMS"}


def test_wrong_dump_and_used_folder_are_refused(built, tmp_path):
    folder, dump = built
    other = tmp_path / "other.xml"
    other.write_text("x")
    with pytest.raises(ValidationError, match="not made from this dump"):
        package(folder, other, tmp_path / "out", 1, "abc")
    with pytest.raises(ValidationError, match="not empty"):
        package(folder, dump, folder, 1, "abc")


def test_large_change_blocks_unless_accepted(built, tmp_path):
    folder, dump = built
    previous = tmp_path / "manifest.json"
    counts = json.loads((folder / "report.json").read_text("utf-8"))
    counts["words"] *= 2
    previous.write_text(json.dumps({"counts": counts}), "utf-8")
    with pytest.raises(ValidationError, match="words"):
        package(folder, dump, tmp_path / "out", 1, "abc", previous)
    assert not (tmp_path / "out").exists()
    assert package(folder, dump, tmp_path / "out", 1, "abc", previous, True)["changes"]


@pytest.mark.parametrize(
    ("group", "key", "value", "blocked"),
    [
        ("words", None, 951, False),
        ("words", None, 949, True),
        ("words", None, 1099, False),
        ("words", None, 1101, True),
        ("items", "meaning", 2300, True),
        ("words_by_layout", "big", 700, True),
        ("words_by_layout", "small", 1, False),
    ],
)
def test_compare(group, key, value, blocked):
    current = copy.deepcopy(COUNTS)
    if key:
        current[group][key] = value
    else:
        current[group] = value
    assert bool(compare(COUNTS, current)) is blocked
