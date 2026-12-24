# Decisions (24 December 2026)

These amend the v1.0 design.

1. v1 covers Tamil entries only. The schema keeps `language`, so an English pack can follow.
2. Tamil entries with only a translation are published in JSONL and SQLite, flagged as having
   no definition. They are not counted as usable Tamil-definition entries.
3. The first two or three releases need manual approval; later ones publish automatically.
4. Code licence: Apache-2.0. Dictionary data: CC BY-SA 4.0.
5. Input is the single `pages-articles` file, not multistream. No resumable download or
   disk-backed staging: the file is about 40 MB.
6. A Tamil language marker is not required. Weaker evidence is accepted and recorded.
7. Translations attach to the entry, not the sense, in v1.
8. Each release archives its source dump, because Wikimedia removes old ones.

Open: who reviews the sample, and the licensing review of imported dictionary text.
