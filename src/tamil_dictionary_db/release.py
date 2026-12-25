"""Package a finished build as release files."""

import gzip
import hashlib
import json
import re
import shutil
import sqlite3
from pathlib import Path
from typing import Any

from .acquire import BASE, WIKI
from .build import SCHEMA_VERSION, ValidationError, validate

MAX_DROP, MAX_RISE = 0.05, 0.10
MAX_LAYOUT_CHANGE, MIN_LAYOUT_WORDS = 0.20, 1000


def compare(previous: dict[str, Any], current: dict[str, Any]) -> list[str]:
    """List suspicious changes in counts since the previous release."""
    problems = []

    def check(name: str, old: int, new: int, drop: float, rise: float) -> None:
        if old and not -drop <= (new - old) / old <= rise:
            problems.append(f"{name}: {old} -> {new} ({(new - old) / old:+.1%})")

    check("words", previous["words"], current["words"], MAX_DROP, MAX_RISE)
    for group in ("words_with", "items"):
        for name, old in previous[group].items():
            check(f"{group}.{name}", old, current[group].get(name, 0), MAX_DROP, MAX_RISE)
    for name, old in previous["words_by_layout"].items():
        if old >= MIN_LAYOUT_WORDS:
            new = current["words_by_layout"].get(name, 0)
            check(f"layout {name}", old, new, MAX_LAYOUT_CHANGE, MAX_LAYOUT_CHANGE)
    return problems


def package(
    build_dir: Path,
    dump: Path,
    out: Path,
    revision: int,
    commit: str,
    previous: Path | None = None,
    accept_changes: bool = False,
) -> dict[str, Any]:
    if revision < 1:
        raise ValidationError("revision must be 1 or more")
    if out.exists() and any(out.iterdir()):
        raise ValidationError(f"{out} is not empty")
    jsonl = build_dir / "tamil-dictionary.jsonl"
    database = build_dir / "tamil-dictionary.sqlite"
    for path in (jsonl, database, build_dir / "report.json"):
        if not path.is_file():
            raise ValidationError(f"missing build file: {path}")
    validate(jsonl, database)
    db = sqlite3.connect(database)
    try:
        metadata = dict(db.execute("SELECT key, value FROM metadata"))
        words = db.execute("SELECT count(*) FROM dictionary").fetchone()[0]
    finally:
        db.close()
    if metadata["dump_sha256"] != _sha256(dump):
        raise ValidationError("the build was not made from this dump")
    if not re.fullmatch(r"\d{8}", metadata["dump_date"]):
        raise ValidationError("the dump has no date in its filename")
    report = json.loads((build_dir / "report.json").read_text("utf-8"))
    if report["words"] != words:
        raise ValidationError("report.json does not belong to this build")

    changes: list[str] = []
    if previous is not None:
        changes = compare(json.loads(previous.read_text("utf-8"))["counts"], report)
        if changes and not accept_changes:
            raise ValidationError(
                "large changes since the last release:\n  " + "\n  ".join(changes)
            )

    version = f"{metadata['dump_date']}-r{revision}"
    out.mkdir(parents=True, exist_ok=True)
    files = []
    for source, kind in ((database, "sqlite"), (jsonl, "jsonl")):
        target = out / f"{source.name}.gz"
        _gzip(source, target)
        files.append({
            "name": target.name,
            "format": kind,
            "compression": "gzip",
            "size": target.stat().st_size,
            "sha256": _sha256(target),
            "uncompressed_size": source.stat().st_size,
            "uncompressed_sha256": _sha256(source),
        })  # fmt: skip
    shutil.copyfile(build_dir / "report.json", out / "quality-report.json")
    counts = {k: report[k] for k in ("words", "words_with", "items", "words_by_layout")}
    manifest = {
        "dataset_version": version,
        "schema_version": SCHEMA_VERSION,
        "builder_commit": commit,
        "sqlite_version": sqlite3.sqlite_version,
        "licence": metadata["licence"],
        "licence_url": metadata["licence_url"],
        "source": {
            "wiki": metadata["source"],
            "dump_date": metadata["dump_date"],
            "dump_file": dump.name,
            "dump_url": f"{BASE}/{WIKI}/{metadata['dump_date']}/{dump.name}",
            "dump_size": dump.stat().st_size,
            "dump_sha256": metadata["dump_sha256"],
        },
        "counts": counts,
        "accepted_changes": changes,
        "files": files,
    }
    text = json.dumps(manifest, ensure_ascii=False, indent=2)
    (out / "manifest.json").write_text(text + "\n", "utf-8")
    (out / "DATA_CARD.md").write_text(_data_card(manifest), "utf-8")
    sums = [f"{_sha256(path)}  {path.name}\n" for path in sorted(out.iterdir())]
    (out / "SHA256SUMS").write_text("".join(sums), "utf-8")
    return {"dataset_version": version, "words": words, "changes": changes}


def _sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _gzip(source: Path, target: Path) -> None:
    # No filename or time in the header, so equal input gives equal output.
    with source.open("rb") as src, target.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=9, mtime=0) as dst:
            shutil.copyfileobj(src, dst, 1 << 20)


def _data_card(manifest: dict[str, Any]) -> str:
    counts, source = manifest["counts"], manifest["source"]
    having = counts["words_with"]
    return f"""# Tamil dictionary dataset {manifest["dataset_version"]}

{counts["words"]:,} Tamil words extracted from [Tamil Wiktionary](https://ta.wiktionary.org),
snapshot {source["dump_date"]}.

| Field | Words that have it |
|---|---|
| Part of speech (`pos`) | {having["pos"]:,} |
| பொருள் (`meaning`) | {having["meaning"]:,} |
| விளக்கம் (`explanation`) | {having["explanation"]:,} |
| English (`english`) | {having["english"]:,} |

## Files

- `tamil-dictionary.sqlite.gz`: look words up by `word` in the `dictionary` table.
- `tamil-dictionary.jsonl.gz`: the same records, one JSON object per line.
- `manifest.json`, `quality-report.json`, `SHA256SUMS`: versions, counts and checksums.

## Source dump

[{source["dump_file"]}]({source["dump_url"]})
SHA-256: `{source["dump_sha256"]}`

Wikimedia removes old dumps after some months, so this link will stop working.

## Limitations

- Text is copied from the wiki, including its mistakes. Extraction can also make mistakes.
- Inflected forms and redirects are not included, so look up the dictionary form of a word.
- English translations belong to the word, not to a particular meaning.
- Pages whose layout was not recognized are left out.
- Words credited to a Siddha medical dictionary, to websites or to modern glossaries are left out,
  because permission to reuse that text is not confirmed.

## Sources credited by Tamil Wiktionary

Besides its contributors' own work, pages credit the Tamil Lexicon (University of Madras),
Kathiraiver Pillai's dictionary, word lists donated by the Tamil Virtual Academy, nikandus, and
Tamil Nadu school textbooks.

## Licence and attribution

The data is available under [{manifest["licence"]}]({manifest["licence_url"]}).
If you share it, credit Tamil Wiktionary contributors, link to the licence, say if you made changes,
and use the same licence for adapted data. Each record's `source_url` links to the page revision it
came from, and the page history there lists the authors.

Changes made: selected sections were extracted and wiki markup was removed.

Please correct definitions on Tamil Wiktionary; later releases will pick them up.
"""
