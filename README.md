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

## Download

Latest release:

- [SQLite](https://github.com/khaleeljageer/tamil-dictionary-db/releases/latest/download/tamil-dictionary.sqlite.gz)
- [JSONL](https://github.com/khaleeljageer/tamil-dictionary-db/releases/latest/download/tamil-dictionary.jsonl.gz)
- [All releases](https://github.com/khaleeljageer/tamil-dictionary-db/releases), with counts, checksums and limitations

Unpack the SQLite file with `gunzip tamil-dictionary.sqlite.gz`, then look up a word in Python:

```python
import sqlite3
import unicodedata

db = sqlite3.connect("tamil-dictionary.sqlite")
word = unicodedata.normalize("NFC", "நூல்")
row = db.execute(
    "SELECT pos, meaning, explanation, english FROM dictionary WHERE word = ?", (word,)
).fetchone()
if row:
    pos, meaning, explanation, english = row
    print(meaning.split("\n") if meaning else "no Tamil meaning")
```

Look up the dictionary form of a word: inflected forms are not included. Some words are left out because
permission to reuse their source is not confirmed; see `docs/sources.md`.

## Build it yourself

    uv sync
    uv run tamil-dictionary-db discover
    uv run tamil-dictionary-db fetch --date 20261201 --cache data/cache
    uv run tamil-dictionary-db build --dump data/cache/20261201/tawiktionary-20261201-pages-articles.xml.bz2 --out data/build

`build` also writes `report.json` (counts), `skipped.csv` (what was left out and why) and
`review.csv` (about 50 entries to check by hand). Rebuilding overwrites them. `inventory` reports the page
layouts in a dump. See `docs/` for the project decisions and text sources.

## Releases

The Release workflow runs on the 5th, 12th and 19th of each month, or by hand from the Actions tab. If
there is a new dump, it builds, checks and packages it, then creates a **draft** release. Nothing is
public until a maintainer opens the draft and publishes it. Versions look like `20261201-r1`: the dump
date and a rebuild number.

A build that loses over 5% or gains over 10% in any main count is blocked. If the change is
intended, run the workflow by hand with "accept changes" ticked.

Set `TDDB_USER_AGENT` to identify your client to Wikimedia when downloading. In GitHub,
set it as a repository variable.

## Licence

- Code: Apache-2.0.
- Dictionary data and other Wiktionary text, including `tests/fixtures/pages.xml`:
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Credit Tamil Wiktionary
  contributors and share adapted data under the same licence.
