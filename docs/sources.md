# Sources of the dictionary text

Checked on snapshot 20261201. This is a maintainer's risk decision, not legal advice. A credit on a page
does not prove that its text was copied. A word can credit several sources.

| Source credited | Words | Decision |
|---|---|---|
| Madras Tamil Lexicon (1924-36, supplement later) | 23,083 | Keep and credit |
| Siddha medical dictionary (book not named) | 9,585 | Held back until the source is confirmed |
| Kathiraiver Pillai dictionary | 4,432 | Keep and credit |
| Tamil Virtual Academy donation | 2,457 | Keep and credit; written permission not found yet |
| Nikandu word lists | 946 | Keep and credit |
| Tamil Nadu textbooks | 377 | Keep and credit; terms unclear |
| Websites | 583 | Left out |
| Modern dictionaries and glossaries | about 58 | Left out |

About 63,500 words credit no specific source.

The rules are in `src/tamil_dictionary_db/sources.py` and apply to every build. Links to Wikimedia
projects and to the University of Chicago's copies of old dictionaries are allowed. `skipped.csv` lists
the words left out by each rule.

To ask the Tamil Wiktionary community:

1. Which book was used for the Siddha medical words (`நிகண்டியம் திட்டச் சொற்கள்`)?
2. Is there written permission for the Tamil Virtual Academy word lists?
