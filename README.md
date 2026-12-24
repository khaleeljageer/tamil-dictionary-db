# tamil-dictionary-db

Builds offline Tamil dictionary datasets (SQLite and JSONL) from Tamil Wiktionary dumps.

Status: pilot. Snapshot download, dump reading, layout inventory and review sampling work.
Definition extraction and database builds are not implemented yet.

    uv sync
    uv run tamil-dictionary-db discover
    uv run tamil-dictionary-db fetch --date 20261201 --cache data/cache
    uv run tamil-dictionary-db inventory --dump data/cache/20261201/tawiktionary-20261201-pages-articles.xml.bz2 --out data/pilot

`inventory` writes `inventory.json` and `review-sample.csv`. See `docs/` for the design,
agreed decisions and pilot findings.

Set `TDDB_USER_AGENT` to identify your client to Wikimedia when downloading.

Code: Apache-2.0. Wiktionary text, including `tests/fixtures/pages.xml`: CC BY-SA 4.0.
