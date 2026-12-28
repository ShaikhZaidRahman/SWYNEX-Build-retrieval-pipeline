# Retrieval pipeline: Document assistant (simulated)

Indexes text chunks and retrieves the relevant excerpt for a question.
All data is **synthetic** practice data for a fictional case.

## Setup and run

Python 3.9 or newer, standard library only. Nothing to install.
Run these from the project folder. `py` is the Windows launcher; on macOS or Linux use `python3`.

```
py validate.py                              # all checks and unit tests; rebuilds outputs/
py -m unittest discover -s tests -v         # unit tests only
py retrieve.py "How do I reset access?"     # ask a question
```

`validate.py` exits with code 0 only if every validation case, supplied question and unit test passes.

## Reproducibility

Outputs contain no dates, timings or machine details. After `py validate.py`, running
`git status` in a fresh clone should report no changes. `.gitattributes` stops Git from
changing line endings, so the input SHA-256 in the log stays the same.
Tested on Linux with Python 3.9, 3.11, 3.12 and 3.13, and on Windows with Python 3.14.10
(screenshots in [`proof/`](proof/README.md)). The output hashes did not change on the Windows run.

Options: `--top-k 1..10` and `--input path/to/file.csv` (or `.json`).

## Workflow: original input to output

1. `data/practice-data.csv` (24 records, 5 fields) is loaded and checked. Missing values and duplicate IDs are rejected.
2. Identical `(section, text)` rows become one chunk that keeps all source IDs: 24 records -> 3 chunks.
3. `section` and `text` are tokenized (stopwords removed, light stemming) and indexed with BM25.
4. A query returns ranked excerpts with scores and source IDs, with status `ok`, `restricted` or `no_match`.

## Files

| Path | Purpose |
|---|---|
| `retrieve.py` | Retrieval code and command line |
| `validate.py` | Validation, baseline comparison and limitation probes |
| `tests/` | Unit tests |
| `data/` | Supplied synthetic inputs, unchanged (`validation-template.csv` is the blank template) |
| `outputs/index.json` | The indexed chunks |
| `outputs/retrieval-results.csv` | Result for each of the 24 input records |
| `outputs/validation-results.csv` | Completed validation template |
| `outputs/evidence.json` | Actual responses behind each validation case |
| `outputs/validation-log.txt`, `outputs/unit-test-log.txt` | Run logs |
| `outputs/limitation-probes.csv` | Extra synthetic queries, including failures |
| `DECISIONS.md` | Assumptions, decisions and limitations |
| `proof/` | Terminal screenshots of a Windows run |

## Results

| Check | Result |
|---|---|
| Validation cases | 6/6 pass |
| Unit tests | 14/14 pass |
| Correct top excerpt, supplied questions | 24/24 (only 3 distinct questions) |
| Same, simple word-overlap baseline | 16/24 |
| Extra limitation probes | 1/4 correct |

**Read these with care.** 24/24 means 3 distinct questions, each repeated 8 times, searched
against 3 chunks. The stemming and stopword list were written with this data in view, and there
is no held-out test set. It shows the pipeline works on the practice case, not general accuracy.

## Task requirements and evidence

| Requirement | Where to look |
|---|---|
| Retrieval code that indexes chunks and returns excerpts | `retrieve.py`, `outputs/index.json` |
| At least three validation cases: expected, observed, evidence | `outputs/validation-results.csv`, `outputs/evidence.json` |
| Normal, missing-input and constraint-violation cases | T01, T02, T03 |
| Input and output identifiable | `data/` and `outputs/` |
| Tools, steps, assumptions, limitations | This file and `DECISIONS.md` |
| Synthetic data labelled; no credentials or real records | `data/README.md` |
| Changes to original input | None; the files in `data/` are unmodified copies |

## What I learned

- **Retrieval comes before answering.** An assistant can only answer well if the right text is found first.
- **Simple methods are a good starting point.** BM25 needs no API keys or downloads, and every score can be explained.
- **Labels must stay out of the index.** Indexing the questions or expected answers would leak answers and inflate the results.
- **Bad input should be rejected clearly.** Testing showed that a row with an unquoted comma was silently cut short, so I fixed it.
- **A perfect score needs context.** 24/24 looks strong, but the data has only 3 distinct questions.
- **Keyword search has limits.** It misses paraphrases such as "I forgot my password" and can match on a single shared word.
- **Reproducibility takes care.** Keeping timestamps out of output files and fixing line endings let the results match across Linux and Windows.

Next, I would test with more varied questions, then compare a relevance threshold and embedding search with this version.
