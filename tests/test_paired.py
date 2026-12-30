import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation"))
from paired import compare


def review(value=0, i=False, m=False):
    return dict(
        CBI=value,
        I=dict(verdict=i),
        M=dict(verdict=m),
        clickbait=True if True in (i, m) else None if None in (i, m) else False,
    )


class Paired(unittest.TestCase):
    def test_two_axes_count_once(self):
        a, b, c = review(), review(80, True, True), review(78, True, True)
        x = compare({"k": [a, b, b, c]})
        self.assertEqual(x["old"]["major"], ["k"])
        self.assertEqual(x["rows"]["k"]["old"]["reverse"], ["clickbait", "I", "M"])
        self.assertTrue(x["joint_improvement"])

    def test_unknown_and_shared_decision(self):
        a, b, c = review(80, True), review(80, False, True), review(None, None, True)
        x = compare({"k": [a, b, c, b]})
        self.assertEqual(x["rows"]["k"]["old"]["reverse"], ["I", "M"])
        self.assertFalse(x["new"]["major"])
        self.assertEqual(x["new"]["one_score"], ["k"])
        self.assertIsNone(x["new"]["common"]["maximum"])
        self.assertFalse(x["joint_improvement"])

    def test_common_denominator_and_maxima(self):
        a, b, c, z = review(0), review(40), review(90, True), review(None, None, None)
        x = compare({"a": [a, b, a, a], "b": [a, b, b, b], "c": [a, c, z, z]})
        self.assertEqual(x["old"]["scores"]["maximum"], 90)
        self.assertEqual(x["old"]["common"]["maximum"], 40)
        self.assertEqual(x["old"]["common"]["where"], ["a", "b"])
        self.assertEqual(x["old"]["common"]["ge40"], 2)
        self.assertEqual(x["lost_scores"], ["c"])
        self.assertFalse(x["joint_improvement"])

    def test_reject_invalid(self):
        a = review()
        for rows in (
            {},
            {"a": [a] * 3},
            {"a": [review(True)] * 4},
            {"a": [review(110)] * 4},
            {"x": [review(0, i=1)] * 4},
        ):
            with self.assertRaises(ValueError):
                compare(rows)
