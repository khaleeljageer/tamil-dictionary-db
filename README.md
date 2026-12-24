# tamil-dictionary-db

Builds offline Tamil dictionary datasets (SQLite and JSONL) from Tamil Wiktionary dumps.

Each word has whatever its Wiktionary page provides; missing parts are left out:

| Field | Content |
|---|---|
| `pos` | part of speech |
| `meaning` | பொருள், Tamil meanings |
| `explanation` | விளக்கம், longer explanation |
| `english` | English translations |

`source_url` links to the exact page revision. In SQLite, look words up in the `dictionary` table by
`word` (Unicode NFC). List fields hold one item per line there, and arrays in JSONL.

Status: the local build works. Automated releases are not set up yet.

    uv sync
    uv run tamil-dictionary-db discover
    uv run tamil-dictionary-db fetch --date 20261201 --cache data/cache
    uv run tamil-dictionary-db build --dump data/cache/20261201/tawiktionary-20261201-pages-articles.xml.bz2 --out data/build

`build` also writes `report.json` (counts), `skipped.csv` (what was left out and why) and
`review.csv` (about 50 entries to check by hand). Rebuilding overwrites them. `inventory` reports the page
layouts in a dump. See `docs/` for the design and decisions.

Set `TDDB_USER_AGENT` to identify your client to Wikimedia when downloading.

Code: Apache-2.0. Wiktionary text, including `tests/fixtures/pages.xml`: CC BY-SA 4.0.
