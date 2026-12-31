# Record selection: Action Design Research in Information Systems

Script used to select publications for a bibliometric seminar paper on Action Design Research (ADR) in Information Systems (IS). It removes duplicates and applies fixed rules. The IS focus of the remaining records is then decided by hand.

## Searches

Both searches were run on 31 December 2026 without filters or date limits.

| Database | Query | Records |
|---|---|---|
| Web of Science | `TS=("action design research" OR ("action research" AND "design science"))` | 276 |
| Scopus | `TITLE-ABS-KEY("action design research" OR ("action research" AND "design science"))` | 844 |

## How to run

Needs Python 3.8 or newer and no extra packages.

1. Repeat the searches and export all records:
   - Web of Science: plain text file, "Full Record and Cited References"
   - Scopus: CSV, all fields
2. Put the unchanged files into a folder called `input` next to the script.
3. Run `python adr_screening.py`.

The results are written to `output`: `screening.csv`, `duplicates.csv` and `prisma_counts.csv`.

## Rules

| Step | Rule |
|---|---|
| Duplicates | Same record ID, same DOI, or same title, first author and outlet class with years at most 1 apart |
| E3 | Removed if not in English |
| E4 | Removed if conference review, correction, erratum, editorial, note or whole book |
| E2 | Removed if title, abstract and author keywords neither name ADR nor mention both action research and design science |
| E1 | IS focus: decided by hand. The script only gives a hint. |

The exact search terms are at the top of `adr_screening.py`.

## Data

The database exports are not included because they are licensed content. `output/prisma_counts.csv` contains the SHA-256 checksums of the original files. Databases are updated all the time, so a later search can return different numbers.

## Use of generative AI

The script and this README were written with Claude (Anthropic).
