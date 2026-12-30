import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluation"))
from bench import aggregate, compare, export, read_answers
from dataset import select


class Benchmark(unittest.TestCase):
    def setUp(self):
        self.collection = select("all")
        self.answers = {
            x["id"]: x["expected"] if x["expected"] else x["anchor"][1] for x in self.collection
        }

    def test_isolation(self):
        self.assertEqual(len(self.collection), 240)
        self.assertEqual(len(self.answers), 240)
        sets = [set(x["group"] for x in select(split)) for split in ("dev", "calibration", "test")]
        self.assertEqual(sum(map(len, sets)), len(set.union(*sets)))
        self.assertTrue(all(r["split"] == "dev" for r in select("pilot")))
        for row in export(self.collection, "display"):
            self.assertTrue(row.keys() <= {"id", "title", "cover", "mechanism", "description"})
        self.assertEqual(len({x["anchor"] for x in self.collection if x["anchor"]}), 45)

    def test_simulated_rater(self):
        result = aggregate(self.collection, self.answers)
        self.assertEqual(result["classification"]["macro_f1_supported"], 1)
        self.assertEqual(result["strength"]["quadratic_kappa"], 1)
        self.assertEqual(result["differences"], [])
        other = {}
        self.assertEqual(compare(self.collection, self.answers, other)["agreement_all"], 0)
        self.assertIsNone(compare(self.collection, other, other)["kappa"])
        self.assertEqual(aggregate(self.collection, other)["classification"]["coverage"], 0)

    def test_preserve_inconclusive(self):
        guess = {k: None if type(v) is int else (False, False) for k, v in self.answers.items()}
        result = aggregate(self.collection, guess)
        self.assertEqual(result["strength"]["paired"], 0)
        self.assertEqual(result["strength"]["exact"], 0)
        self.assertGreater(result["unresolved"]["unsupported_answers"], 0)
        self.assertLess(result["classification"]["macro_f1_supported"], 1)

    def test_known_positive_with_unknown_type(self):
        row = next(row for row in self.collection if row["expected"] == (True, None))
        result = aggregate([row], {row["id"]: (True, None)})
        self.assertEqual(result["overall"]["true_positives"], 1)
        self.assertEqual(result["unresolved"]["agreement"], 1)
        normal = next(row for row in self.collection if row["expected"] == (False, False))
        false_alarm = aggregate([normal], {normal["id"]: (True, None)})
        self.assertEqual(false_alarm["overall"]["false_positives"], 1)
        self.assertEqual(false_alarm["classification"]["false_positive_normal"], 1)

    def test_strict_input(self):
        q = next(x for x in self.collection if x["expected"])
        path = Mock()
        row = dict(id=q["id"], I=1, M=False)
        path.read_text.return_value = json.dumps(row)
        with self.assertRaises(ValueError):
            read_answers(path, [q])
        row["I"] = True
        path.read_text.return_value = "\n".join([json.dumps(row)] * 2)
        with self.assertRaises(ValueError):
            read_answers(path, [q])
