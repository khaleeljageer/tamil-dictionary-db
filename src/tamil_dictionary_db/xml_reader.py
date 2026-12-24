"""Stream pages from a MediaWiki XML dump."""

import bz2
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from lxml import etree


class DumpError(Exception):
    pass


@dataclass(frozen=True)
class Page:
    namespace: int
    page_id: int
    title: str
    redirect: str | None
    revision_id: int
    revision_time: str | None
    text: str


def read_pages(path: Path) -> Iterator[Page]:
    opener = bz2.open if path.suffix == ".bz2" else open
    try:
        with opener(path, "rb") as stream:
            for _, element in etree.iterparse(
                stream, tag="{*}page", resolve_entities=False, no_network=True, load_dtd=False
            ):
                yield _page(element)
                element.clear()
                while element.getprevious() is not None:
                    del element.getparent()[0]
    except (etree.XMLSyntaxError, EOFError, OSError) as e:
        raise DumpError(f"{path}: {e}") from e


def _page(element: etree._Element) -> Page:
    def required(name: str) -> str:
        value = element.findtext(name)
        if not value:
            raise DumpError(f"page {element.findtext('{*}title')!r} lacks {name}")
        return value

    redirect = element.find("{*}redirect")
    return Page(
        namespace=int(required("{*}ns")),
        page_id=int(required("{*}id")),
        title=required("{*}title"),
        redirect=None if redirect is None else redirect.get("title"),
        revision_id=int(required("{*}revision/{*}id")),
        revision_time=element.findtext("{*}revision/{*}timestamp"),
        text=element.findtext("{*}revision/{*}text") or "",
    )
