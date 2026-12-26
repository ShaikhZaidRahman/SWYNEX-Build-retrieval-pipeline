# Assumptions, decisions and limitations

## Assumptions
- The supplied files are synthetic and may be used for this exercise.
- "Retrieval" means returning excerpts, not generating an answer.
- `mock-input.json` holds the same records as the CSV (checked by a unit test).
- No output from a preceding task was available, so a small baseline (raw word overlap,
  in `validate.py`) was reconstructed from the supplied input, as the learning guide allows.

## Decisions
| Decision | Reason |
|---|---|
| BM25 keyword search, standard library | Reproducible, no API keys or downloads, easy to inspect |
| No embeddings or language model | Not needed for 3 short chunks; the cost is weak paraphrase matching |
| One chunk per distinct section and text | Texts are one sentence; avoids 8 identical results |
| Do not index `question` or `expected_answer` | They are evaluation labels; indexing them would leak answers |
| Reject missing values | The guide says not to silently replace them |
| `Privacy` section returns `restricted` and only the policy excerpt | Tells a later answering step to abstain |
| Query limit of 500 characters, `top_k` 1 to 10 | Documented, testable constraints |

## Limitations
- Matches words, not meaning. "I forgot my password" and "Show me another person's file" find nothing.
- One shared word is enough to match: "How do I reset my router?" wrongly returns the account excerpt.
- There is no relevance threshold; choosing one needs more varied data.
- `restricted` is a label based on the top result, **not** access control or a security filter.
- English only. The stemmer is very crude.
- The index is rebuilt in memory on each run; this is not meant for large collections.

## Possible next steps
Collect varied and unanswerable questions, keep some held out, then compare a relevance
threshold and embedding search against this BM25 version.
