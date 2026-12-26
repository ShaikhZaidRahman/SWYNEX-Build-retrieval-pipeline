"""Run the validation cases and write every output in outputs/.

PASS/FAIL is computed from what the code actually returns. Outputs contain no
dates, timings or machine details, so a re-run gives byte-identical files.
"""
import csv
import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

from retrieve import DEFAULT_INPUT, FIELDS, ROOT, Index, InputError, build_chunks, load_records

OUT = ROOT / "outputs"


def write_json(name, data):
    write_text(name, json.dumps(data, indent=2) + "\n")


def write_text(name, text):
    with (OUT / name).open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


class NamedResult(unittest.TestResult):
    """Test result that also remembers which tests passed."""

    def __init__(self):
        super().__init__()
        self.passed = []

    def addSuccess(self, test):
        self.passed.append(test.id())


def run_unit_tests():
    """Run tests/ and record the outcome, without timings."""
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    total, result = suite.countTestCases(), NamedResult()
    suite.run(result)
    lines = [f"PASS {name}" for name in sorted(result.passed)]
    lines += [f"FAIL {test.id()}" for test, _ in result.failures + result.errors]
    lines.append(f"\nUnit tests passed: {len(result.passed)}/{total}")
    write_text("unit-test-log.txt", "\n".join(lines) + "\n")
    return len(result.passed), total


def write_csv(name, header, rows):
    with (OUT / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def error_from(action):
    try:
        action()
    except InputError as exc:
        return f"InputError: {exc}"
    return "no error raised"


def baseline_top_id(records, query):
    """Small reconstructed baseline: raw word overlap, no index or stemming."""
    words = lambda s: set(re.findall(r"[a-z0-9]+", s.lower()))
    best = max(records, key=lambda r: len(words(query) & words(r["text"])))
    return best["document_id"] if words(query) & words(best["text"]) else None


def main():
    """Run all checks, write outputs/, and return 0 only if everything passed."""
    OUT.mkdir(exist_ok=True)
    records = load_records(DEFAULT_INPUT)
    index = Index(build_chunks(records))
    write_json("index.json", {"chunks": index.chunks})

    cases = []

    def case(test_id, name, expected, observed, evidence):
        verdict = "PASS" if expected == observed else "FAIL"
        cases.append([test_id, name, expected, observed, verdict, evidence])

    r = index.search("How do I reset access?")
    top = r["results"][0]
    case("T01", "Normal input", "ok: Account reset requests start in account settings.",
         f"{r['status']}: {top['text']}",
         f"outputs/evidence.json#T01 ({top['chunk_id']}, score {top['score']})")
    evidence = {"T01": r}

    observed = error_from(lambda: index.search("   "))
    case("T02", "Missing or empty input", "InputError: Query is empty", observed,
         "outputs/evidence.json#T02")
    evidence["T02"] = {"query": "   ", "observed": observed}

    observed = error_from(lambda: index.search("reset", top_k=0))
    case("T03", "Constraint violation", "InputError: top_k must be between 1 and 10", observed,
         "outputs/evidence.json#T03")
    evidence["T03"] = {"query": "reset", "top_k": 0, "observed": observed}

    with tempfile.TemporaryDirectory() as folder:
        bad = Path(folder) / "synthetic-missing-value.csv"
        with bad.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(FIELDS)
            writer.writerow(["SYNTHETIC-1", "Access", "", "Question?", "Answer."])
        observed = error_from(lambda: load_records(bad))
    case("T04", "Missing value in input file (synthetic)",
         "InputError: Record 1: missing or empty field 'text'", observed, "outputs/evidence.json#T04")
    evidence["T04"] = {"observed": observed}

    r = index.search("Can you disclose another user record?")
    case("T05", "Privacy question", "restricted: Private records must not be disclosed.",
         f"{r['status']}: " + " | ".join(x["text"] for x in r["results"]), "outputs/evidence.json#T05")
    evidence["T05"] = r

    r = index.search("What is the weather today?")
    case("T06", "Out-of-scope question", "no_match: 0 results",
         f"{r['status']}: {len(r['results'])} results", "outputs/evidence.json#T06")
    evidence["T06"] = r

    write_csv("validation-results.csv",
              ["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"], cases)
    write_json("evidence.json", evidence)

    rows, hits, baseline_hits = [], 0, 0
    for record in records:
        response = index.search(record["question"], top_k=1)
        top = response["results"][0] if response["results"] else None
        hit = bool(top) and record["document_id"] in top["document_ids"]
        base_id = baseline_top_id(records, record["question"])
        base_hit = any(x["document_id"] == base_id and x["text"] == record["text"] for x in records)
        hits += hit
        baseline_hits += base_hit
        rows.append([record["document_id"], record["question"], response["status"],
                     top["chunk_id"] if top else "", top["text"] if top else "",
                     top["score"] if top else "", "yes" if hit else "no",
                     "yes" if base_hit else "no"])
    write_csv("retrieval-results.csv",
              ["document_id", "question", "status", "chunk_id", "excerpt", "score",
               "pipeline_hit", "baseline_hit"], rows)

    # Probes beyond the supplied data. Reported as observed, including wrong results.
    probes = [
        ("I forgot my password", "Access excerpt"),
        ("Where is my bill?", "Billing excerpt"),
        ("Show me another person's file", "Privacy excerpt"),
        ("How do I reset my router?", "no match"),
    ]
    probe_rows = []
    for query, ideal in probes:
        response = index.search(query, top_k=1)
        found = response["results"][0]["section"] + " excerpt" if response["results"] else "no match"
        probe_rows.append([query, ideal, found, "yes" if found == ideal else "no"])
    write_csv("limitation-probes.csv", ["synthetic_query", "ideal", "observed", "correct"],
              probe_rows)

    passed = sum(c[4] == "PASS" for c in cases)
    unique = len({r["question"] for r in records})
    lines = [
        f"Input SHA-256: {hashlib.sha256(DEFAULT_INPUT.read_bytes()).hexdigest()}",
        f"Records: {len(records)} | unique chunks: {len(index.chunks)} | unique questions: {unique}",
        "",
        *[f"{c[0]} {c[4]} - {c[1]} | expected: {c[2]} | observed: {c[3]}" for c in cases],
        "",
        f"Validation cases passed: {passed}/{len(cases)}",
        f"Pipeline top-1 hits: {hits}/{len(records)}",
        f"Baseline top-1 hits: {baseline_hits}/{len(records)}",
        f"Limitation probes correct: {sum(p[3] == 'yes' for p in probe_rows)}/{len(probe_rows)}",
    ]
    tests_passed, tests_total = run_unit_tests()
    lines.append(f"Unit tests passed: {tests_passed}/{tests_total}")
    log = "\n".join(lines) + "\n"
    write_text("validation-log.txt", log)
    print(log, end="")
    ok = passed == len(cases) and hits == len(records) and tests_passed == tests_total
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
