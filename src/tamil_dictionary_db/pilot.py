"""Report which layouts, templates and headings the dump contains."""

import json
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from .layout import COMMENT, HEADING, TEMPLATE, language_evidence, layout
from .xml_reader import Page


def run_pilot(pages: Iterable[Page], out: Path) -> None:
    namespaces: Counter[int] = Counter()
    strata_counts: Counter[str] = Counter()
    templates: Counter[str] = Counter()
    headings: Counter[str] = Counter()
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


def _ranked(counter: Counter[str]) -> dict[str, int]:
    return dict(sorted(counter.items(), key=lambda item: (-item[1], item[0])))
