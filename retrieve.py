"""Retrieval pipeline: load -> validate -> chunk -> BM25 index -> retrieve excerpts.

Python standard library only. All data is synthetic practice data.
"""
import argparse
import csv
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = ROOT / "data" / "practice-data.csv"
FIELDS = ("document_id", "section", "text", "question", "expected_answer")
RESTRICTED_SECTIONS = {"Privacy"}
MAX_TOP_K = 10
MAX_QUERY_CHARS = 500
K1, B = 1.5, 0.75  # standard BM25 constants, not tuned

STOPWORDS = frozenset(
    "a an and are as at be been by can could do does for from how i in is it me "
    "must my not of on or our should that the their this to was we what when "
    "where which who will with would you your".split()
)


class InputError(ValueError):
    """Raised for invalid input files or queries."""


def stem(word):
    """Very light suffix stripping, so 'disclose' and 'disclosed' match."""
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3 and not word.endswith("ss"):
            word = word[: -len(suffix)]
            break
    if word.endswith("e") and len(word) > 3:
        word = word[:-1]
    return word


def tokenize(text):
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]


def load_records(path):
    """Read CSV or JSON. Bad rows are rejected, never silently filled or skipped."""
    path = Path(path)
    if not path.is_file():
        raise InputError(f"Input file not found: {path}")
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            if path.suffix.lower() == ".json":
                rows = json.load(handle)
                if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                    raise InputError("JSON input must be a list of objects")
            else:
                rows = list(csv.DictReader(handle))
    except UnicodeDecodeError as exc:
        raise InputError("Input file is not valid UTF-8") from exc
    except json.JSONDecodeError as exc:
        raise InputError(f"Invalid JSON: {exc}") from exc
    except csv.Error as exc:
        raise InputError(f"Invalid CSV: {exc}") from exc
    if not rows:
        raise InputError("Input has no records")
    seen = set()
    for number, row in enumerate(rows, start=1):
        if None in row:  # csv.DictReader stores surplus values under the key None
            raise InputError(f"Record {number}: more values than header columns")
        for field in FIELDS:
            value = row.get(field)
            if not isinstance(value, str) or not value.strip():
                raise InputError(f"Record {number}: missing or empty field '{field}'")
        if row["document_id"] in seen:
            raise InputError(f"Record {number}: duplicate document_id '{row['document_id']}'")
        seen.add(row["document_id"])
    return rows


def build_chunks(records):
    """One chunk per distinct (section, text); every source document_id is kept.

    'question' and 'expected_answer' are deliberately NOT indexed: they are
    evaluation labels, and indexing them would leak the answers.
    """
    grouped = {}
    for record in records:
        key = (record["section"].strip(), record["text"].strip())
        grouped.setdefault(key, []).append(record["document_id"])
    return [
        {"chunk_id": f"CHUNK-{n:03d}", "section": section, "text": text, "document_ids": ids}
        for n, ((section, text), ids) in enumerate(grouped.items(), start=1)
    ]


class Index:
    """In-memory BM25 index over chunk section + text."""

    def __init__(self, chunks):
        self.chunks = chunks
        self.term_counts = [Counter(tokenize(f"{c['section']} {c['text']}")) for c in chunks]
        self.lengths = [sum(t.values()) for t in self.term_counts]
        self.average_length = sum(self.lengths) / len(self.lengths)
        self.doc_freq = Counter(term for counts in self.term_counts for term in counts)

    def score(self, terms, position):
        """BM25 score of one chunk for the query terms."""
        counts, total = self.term_counts[position], len(self.chunks)
        score = 0.0
        for term in terms:
            tf = counts.get(term, 0)
            if not tf:
                continue
            df = self.doc_freq[term]
            idf = math.log(1 + (total - df + 0.5) / (df + 0.5))
            norm = K1 * (1 - B + B * self.lengths[position] / self.average_length)
            score += idf * tf * (K1 + 1) / (tf + norm)
        return score

    def search(self, query, top_k=3):
        """Return {query, status, results}; status is ok, restricted or no_match."""
        if not isinstance(query, str) or not query.strip():
            raise InputError("Query is empty")
        if len(query) > MAX_QUERY_CHARS:
            raise InputError(f"Query is longer than {MAX_QUERY_CHARS} characters")
        if not isinstance(top_k, int) or not 1 <= top_k <= MAX_TOP_K:
            raise InputError(f"top_k must be between 1 and {MAX_TOP_K}")
        terms = sorted(set(tokenize(query)))
        scored = [(self.score(terms, i), i) for i in range(len(self.chunks))]
        ranked = sorted((s for s in scored if s[0] > 0), key=lambda s: (-s[0], s[1]))[:top_k]
        results = [
            dict(self.chunks[i], rank=rank, score=round(score, 4))
            for rank, (score, i) in enumerate(ranked, start=1)
        ]
        if not results:
            status = "no_match"
        elif results[0]["section"] in RESTRICTED_SECTIONS:
            status, results = "restricted", results[:1]  # policy excerpt only
        else:
            status = "ok"
        return {"query": query, "status": status, "results": results}


def build_index(path=DEFAULT_INPUT):
    """Load, validate, chunk and index one input file."""
    return Index(build_chunks(load_records(path)))


def main(argv=None):
    """Command line entry point. Exit code 0 on success, 2 on bad input."""
    parser = argparse.ArgumentParser(description="Retrieve relevant excerpts.")
    parser.add_argument("query", help="question to search for")
    parser.add_argument("--input", default=DEFAULT_INPUT, help="CSV or JSON input")
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args(argv)
    try:
        response = build_index(args.input).search(args.query, args.top_k)
    except InputError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(response, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
