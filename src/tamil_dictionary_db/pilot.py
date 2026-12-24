"""Pilot reports: what the dump contains, and a stratified sample for human review."""

import csv
import json
import random
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from .layout import COMMENT, HEADING, TEMPLATE, language_evidence, layout
from .xml_reader import Page

FIELDS = [
    "page_id", "revision_id", "title", "evidence", "layout", "url",
    "is_tamil_entry", "expected_definitions", "reviewer_notes",
]  # fmt: skip


def run_pilot(pages: Iterable[Page], out: Path, sample_size: int = 500, seed: int = 1) -> None:
    namespaces: Counter[int] = Counter()
    strata_counts: Counter[str] = Counter()
    templates: Counter[str] = Counter()
    headings: Counter[str] = Counter()
    strata: dict[tuple[str, str], list[dict[str, object]]] = {}
    redirects = not_tamil = 0

    for page in pages:
        namespaces[page.namespace] += 1
        if page.namespace != 0:
            continue
        if page.redirect is not None:
            redirects += 1
            continue
        evidence = language_evidence(page.title, page.text)
        if evidence is None:
            not_tamil += 1
            continue
        kind = layout(page.text)
        strata_counts[f"{evidence} / {kind}"] += 1
        body = COMMENT.sub("", page.text)
        templates.update(set(TEMPLATE.findall(body)))
        headings.update({m[1] for m in HEADING.findall(body)})
        strata.setdefault((evidence, kind), []).append(
            {
                "page_id": page.page_id,
                "revision_id": page.revision_id,
                "title": page.title,
                "evidence": evidence,
                "layout": kind,
                "url": f"https://ta.wiktionary.org/w/index.php?oldid={page.revision_id}",
            }
        )

    out.mkdir(parents=True, exist_ok=True)
    report = {
        "namespaces": {str(k): v for k, v in sorted(namespaces.items())},
        "main_namespace": {
            "redirects": redirects,
            "no_tamil_evidence": not_tamil,
            "tamil_candidates": sum(strata_counts.values()),
        },
        "strata_pages": _ranked(strata_counts),
        "template_pages": _ranked(templates),
        "heading_pages": _ranked(headings),
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    (out / "inventory.json").write_text(text + "\n", "utf-8")
    # utf-8-sig so that spreadsheet programs detect Tamil text correctly.
    with (out / "review-sample.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(stratified_sample(strata, sample_size, seed))


def _ranked(counter: Counter[str]) -> dict[str, int]:
    return dict(sorted(counter.items(), key=lambda item: (-item[1], item[0])))


def stratified_sample(
    strata: dict[tuple[str, str], list[dict[str, object]]], size: int, seed: int
) -> list[dict[str, object]]:
    """Half spread evenly over strata, so rare layouts appear; the rest drawn at random."""
    rng = random.Random(seed)
    pools = [rng.sample(strata[key], len(strata[key])) for key in sorted(strata)]
    if not pools:
        return []
    quota = max(1, size // 2 // len(pools))
    chosen = [row for pool in pools for row in pool[:quota]]
    rest = [row for pool in pools for row in pool[quota:]]
    chosen += rng.sample(rest, min(len(rest), max(0, size - len(chosen))))
    return chosen[:size]
