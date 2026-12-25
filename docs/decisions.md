# Decisions (24 December 2026)

Later decisions replace earlier ones where noted. The original v1.0 design document is in the Git
history.

1. v1 covers Tamil entries only. The schema keeps `language`, so an English pack can follow.
2. Tamil entries with only a translation are published in JSONL and SQLite, flagged as having
   no definition. They are not counted as usable Tamil-definition entries.
3. The first two or three releases need manual approval; later ones publish automatically.
4. Code licence: Apache-2.0. Dictionary data: CC BY-SA 4.0.
5. Input is the single `pages-articles` file, not multistream. No resumable download or
   disk-backed staging: the file is about 40 MB.
6. A Tamil language marker is not required. Weaker evidence is accepted and recorded.
7. Translations attach to the entry, not the sense, in v1.
8. (Replaced by 15.) Each release archives its source dump, because Wikimedia removes old ones.

## Simplified format (replaces decision 2 and the original seven-table design)

9. One flat record per word: part of speech, பொருள், விளக்கம், English, source link. Parts the page
   lacks are left out. A word is included if it has at least one of பொருள், விளக்கம் or English.
10. SQLite has one `dictionary` table and a small `metadata` table. JSONL holds the same data.
11. Examples, other languages, etymology and redirects are not included in v1.
12. A check of about 50 entries replaces the 500-page annotated sample.

## Releases (replaces decision 3)

13. The workflow only creates draft releases, and a maintainer publishes them. Automatic publishing can
    be reconsidered after two or three releases.
14. Words credited to a Siddha medical dictionary, websites or modern glossaries are left out. See
    `sources.md`.
15. Releases link to the source dump and give its checksum, but do not attach it, because it contains
    the held-back text. Maintainers keep their own copy to repeat old builds.

Open: the two questions to the Tamil Wiktionary community in `sources.md`.
