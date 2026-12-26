"""Unit tests. All extra inputs created here are synthetic."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from retrieve import InputError, build_chunks, build_index, load_records  # noqa: E402

HEADER = "document_id,section,text,question,expected_answer\n"
ROW = "SYNTHETIC-1,Access,Text.,Question?,Answer.\n"


def run_cli(*args):
    return subprocess.run([sys.executable, str(ROOT / "retrieve.py"), *args],
                          capture_output=True, text=True)


class RetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = load_records(ROOT / "data" / "practice-data.csv")
        cls.index = build_index()

    def test_csv_and_json_inputs_match(self):
        self.assertEqual(self.records, load_records(ROOT / "data" / "mock-input.json"))

    def test_duplicates_merged_without_losing_ids(self):
        chunks = build_chunks(self.records)
        self.assertEqual(len(chunks), 3)
        self.assertEqual(sum(len(c["document_ids"]) for c in chunks), 24)

    def test_every_question_finds_its_excerpt(self):
        for record in self.records:
            top = self.index.search(record["question"], top_k=1)["results"][0]
            self.assertIn(record["document_id"], top["document_ids"])

    def test_labels_are_not_indexed(self):
        self.assertEqual(self.index.search("abstain")["status"], "no_match")

    def test_invalid_queries(self):
        for query, top_k in (("", 3), ("x" * 501, 3), ("reset", 0), ("reset", 11)):
            with self.assertRaises(InputError):
                self.index.search(query, top_k)

    def test_missing_file(self):
        with self.assertRaises(InputError):
            load_records(ROOT / "data" / "does-not-exist.csv")

    def assert_rejected(self, content, message, name="synthetic.csv"):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / name
            path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
            with self.assertRaisesRegex(InputError, message):
                load_records(path)

    def test_empty_files(self):
        self.assert_rejected("", "no records")
        self.assert_rejected(HEADER, "no records")
        self.assert_rejected("[]", "no records", "synthetic.json")

    def test_missing_column(self):
        self.assert_rejected("document_id,section\nSYNTHETIC-1,Access\n", "'text'")

    def test_extra_values_are_not_silently_dropped(self):
        self.assert_rejected(HEADER + "SYNTHETIC-1,Access,Reset here, then wait.,Q?,A.\n",
                             "more values")

    def test_duplicate_id(self):
        self.assert_rejected(HEADER + ROW + ROW, "duplicate document_id")

    def test_bad_encoding_and_bad_json(self):
        self.assert_rejected(b"\xff\xfe\x00", "UTF-8")
        self.assert_rejected("{not json", "Invalid JSON", "synthetic.json")
        self.assert_rejected(json.dumps({"a": 1}), "list of objects", "synthetic.json")

    def test_top_k_boundaries_and_type(self):
        self.assertEqual(len(self.index.search("reset invoice", 1)["results"]), 1)
        self.assertEqual(len(self.index.search("reset invoice", 10)["results"]), 2)
        for bad in (-1, "3", 2.5):
            with self.assertRaises(InputError):
                self.index.search("reset", bad)

    def test_ranking_is_ordered_and_repeatable(self):
        first = self.index.search("reset invoice records")
        scores = [r["score"] for r in first["results"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(first, build_index().search("reset invoice records"))

    def test_command_line(self):
        good = run_cli("How do I reset access?")
        self.assertEqual(good.returncode, 0)
        self.assertEqual(json.loads(good.stdout)["status"], "ok")
        for args in ([""], ["reset", "--top-k", "0"], ["reset", "--input", "no-such.csv"]):
            bad = run_cli(*args)
            self.assertEqual(bad.returncode, 2)
            self.assertTrue(bad.stderr.startswith("Error:"))
            self.assertNotIn("Traceback", bad.stderr)


if __name__ == "__main__":
    unittest.main()
