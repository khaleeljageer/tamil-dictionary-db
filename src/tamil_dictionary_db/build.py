"""Write the dictionary as JSONL and SQLite, with a report of what was left out."""

import csv
import hashlib
import json
import random
import re
import sqlite3
import unicodedata
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .extractor import TAMIL, extract
from .layout import language_evidence, layout
from .sources import restricted_source
from .xml_reader import read_pages

SCHEMA_VERSION = 1
LICENCE = "CC BY-SA 4.0"
LICENCE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
LISTS = ("pos", "meaning", "explanation", "english")

SCHEMA = """
CREATE TABLE dictionary (
    page_id INTEGER PRIMARY KEY,
    word TEXT NOT NULL UNIQUE,
    pos TEXT,          -- list columns hold one item per line; NULL when the page has none
    meaning TEXT,
    explanation TEXT,
    english TEXT,
    language_evidence TEXT NOT NULL,
    revision_id INTEGER NOT NULL,
    source_url TEXT NOT NULL,
    CHECK (coalesce(meaning, explanation, english) IS NOT NULL)
);
CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

Row = dict[str, Any]


class ValidationError(Exception):
    pass


def build(dump: Path, out: Path) -> dict[str, Any]:
    rows: list[Row] = []
    strata: dict[int, str] = {}
    skipped: list[tuple[str, str, int]] = []
    unknown: Counter[str] = Counter()
    for page in read_pages(dump):
        if page.namespace != 0:
            continue
        if page.redirect is not None:
            skipped.append(("redirect", page.title, page.page_id))
            continue
        evidence = language_evidence(page.title, page.text)
        if evidence is None:
            skipped.append(("not Tamil", page.title, page.page_id))
            continue
        if not TAMIL.search(page.title):
            skipped.append(("title not in Tamil script", page.title, page.page_id))
            continue
        word = unicodedata.normalize("NFC", page.title)
        record = extract(word, page.text, unknown)
        if not record.usable:
            skipped.append(("nothing to show", page.title, page.page_id))
            continue
        if source := restricted_source(word, page.text):
            skipped.append((f"held back: {source}", page.title, page.page_id))
            continue
        row: Row = {"word": word}
        row |= {name: values for name in LISTS if (values := getattr(record, name))}
        row |= {
            "language_evidence": evidence,
            "page_id": page.page_id,
            "revision_id": page.revision_id,
            "source_url": f"https://ta.wiktionary.org/w/index.php?oldid={page.revision_id}",
        }
        rows.append(row)
        strata[page.page_id] = f"{evidence} / {layout(page.text)}"
    rows.sort(key=lambda row: row["page_id"])
    skipped.sort()

    out.mkdir(parents=True, exist_ok=True)
    jsonl, database = out / "tamil-dictionary.jsonl", out / "tamil-dictionary.sqlite"
    new_jsonl, new_database = out / "jsonl.tmp", out / "sqlite.tmp"
    with new_jsonl.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    _write_database(new_database, new_jsonl, dump)
    validate(new_jsonl, new_database)
    new_jsonl.replace(jsonl)
    new_database.replace(database)

    reasons = Counter(reason for reason, _, _ in skipped)
    report = {
        "words": len(rows),
        "words_with": {name: sum(name in row for row in rows) for name in LISTS},
        "items": {name: sum(len(row.get(name, ())) for row in rows) for name in LISTS},
        "language_evidence": dict(sorted(Counter(r["language_evidence"] for r in rows).items())),
        "words_by_layout": dict(sorted(Counter(strata.values()).items())),
        "skipped": dict(sorted(reasons.items())),
        "unhandled_templates": dict(sorted(unknown.items(), key=lambda x: (-x[1], x[0]))[:200]),
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    (out / "report.json").write_text(text + "\n", "utf-8")
    with (out / "skipped.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("reason", "title", "page_id"))
        writer.writerows(s for s in skipped if s[0] != "not Tamil")
    _write_review(out / "review.csv", rows, strata)
    return {key: report[key] for key in ("words", "words_with", "skipped")}


def _read_jsonl(path: Path) -> Iterator[Row]:
    with path.open(encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def _columns(row: Row) -> tuple[Any, ...]:
    lists = ("\n".join(row[name]) if name in row else None for name in LISTS)
    ids = (row["language_evidence"], row["revision_id"], row["source_url"])
    return (row["page_id"], row["word"], *lists, *ids)


def _write_database(path: Path, jsonl: Path, dump: Path) -> None:
    path.unlink(missing_ok=True)
    with dump.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    date = re.search(r"\d{8}", dump.name)
    metadata = {
        "schema_version": str(SCHEMA_VERSION),
        "source": "Tamil Wiktionary, https://ta.wiktionary.org",
        "dump_file": dump.name,
        "dump_date": date[0] if date else "unknown",
        "dump_sha256": digest,
        "licence": LICENCE,
        "licence_url": LICENCE_URL,
        "changes": "Selected sections were extracted and wiki markup was removed.",
    }
    db = sqlite3.connect(path)
    try:
        db.executescript(SCHEMA)
        db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        rows = (_columns(row) for row in _read_jsonl(jsonl))
        db.executemany("INSERT INTO dictionary VALUES (?,?,?,?,?,?,?,?,?)", rows)
        db.executemany("INSERT INTO metadata VALUES (?,?)", sorted(metadata.items()))
        db.commit()
        db.execute("VACUUM")
    except sqlite3.IntegrityError as e:
        raise ValidationError(f"invalid record: {e}") from e
    finally:
        db.close()


def validate(jsonl: Path, database: Path) -> None:
    """Check that both files hold the same, clean records."""
    db = sqlite3.connect(database)
    try:
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValidationError("SQLite integrity check failed")
        stored = db.execute("SELECT * FROM dictionary ORDER BY page_id")
        count = 0
        for row in _read_jsonl(jsonl):
            count += 1
            if stored.fetchone() != _columns(row):
                raise ValidationError(f"JSONL and SQLite differ at page {row['page_id']}")
            for name in LISTS:
                for item in row.get(name, ()):
                    if not item.strip() or re.search(r"[\x00-\x1f]|\[\[|\]\]|\{\{|\}\}", item):
                        raise ValidationError(f"unclean {name} in {row['word']}: {item!r}")
        if stored.fetchone() is not None:
            raise ValidationError("SQLite has more records than JSONL")
        if count == 0:
            raise ValidationError("no records were extracted")
    finally:
        db.close()


def _write_review(path: Path, rows: list[Row], strata: dict[int, str]) -> None:
    """30 random entries to estimate accuracy, then up to 20 from the rarer layouts."""
    rng = random.Random(1)
    chosen = [("random", row) for row in rng.sample(rows, min(30, len(rows)))]
    used = {row["page_id"] for _, row in chosen}
    groups: dict[str, list[Row]] = {}
    for row in rows:
        if row["page_id"] not in used:
            groups.setdefault(strata[row["page_id"]], []).append(row)
    rare = sorted(groups, key=lambda name: (len(groups[name]), name))[:20]
    chosen += [("rare layout", rng.choice(groups[name])) for name in rare]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("group", "word", *LISTS, "page", "correct (yes/no)", "what is wrong"))
        for group, row in chosen:
            lists = ("\n".join(row.get(name, ())) for name in LISTS)
            writer.writerow((group, row["word"], *lists, row["source_url"], "", ""))
