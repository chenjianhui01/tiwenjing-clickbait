"""Controlled changes to the same record exercise the invariant list in chapter 16."""

import copy
import itertools
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/tiwenjing-clickbait"
sys.path.insert(0, str(SKILL / "scripts"))
from review import VERSION, fuse, review

EXAMPLES = {
    row["id"]: row
    for row in json.loads((SKILL / "references/examples.json").read_text(encoding="utf8"))
}


def current(key="B"):
    return {**copy.deepcopy(EXAMPLES[key]), "version": VERSION}


class Invariants(unittest.TestCase):
    def test_medium_paths_need_their_own_proof(self):
        cases = [
            ("IA1", {"IM01": "blur_key", "IM03": "hyperbole"}, None),
            ("IA2", {"IM04": "miss_gain", "IM06": "prestige"}, None),
            ("IA3", {"IM02": "emphasis", "IM03": "hyperbole"}, "同一工具、用途和人群，仅去除刺激"),
            ("IA4", {"IM01": "blur_key", "IM09": "stimulate"}, "原尺寸卡片中动画挡住关键限制"),
        ]
        for code, signals, control in cases:
            with self.subTest(code=code):
                row = current("A")
                row["scope"]["sensory"] = "checked"
                group = dict(
                    impact=code,
                    reason="已定位共同影响",
                    remove={k: "移除后不再足够" for k in signals},
                )
                if control:
                    group["control"] = control
                row["readings"] = [
                    dict(
                        signals={
                            k: dict(anchor=v, refs=["T"], reason="分别有独立语义")
                            for k, v in signals.items()
                        },
                        separation="移除其中一项不影响另一项成立",
                        combination=group,
                    )
                ]
                result = review(row)
                self.assertEqual(result["I"]["readings"][0]["paths"], ["C"])
                self.assertEqual(result["I"]["score"], 60)
                if control:
                    del group["control"]
                else:
                    group["impact"] = "IA2" if code == "IA1" else "IA1"
                with self.assertRaises(ValueError):
                    review(row)

    def test_fusion_monotonicity_and_order(self):
        # T01, T11, T20. Candidate extremes for each legal impact band.
        sample = [
            dict(grade=i, score=v)
            for i, values in enumerate([(1, 15, 29), (30, 45, 59), (60, 70, 85)], 1)
            for v in values
        ]
        for issues in itertools.product(sample, repeat=4):
            grade, value = fuse(issues)
            self.assertEqual(grade, max(issue["grade"] for issue in issues))
            self.assertGreaterEqual(value, fuse(issues[:-1])[1])
            self.assertLessEqual(value, 92.65)
            self.assertEqual((grade, value), fuse(issues[::-1]))

    def test_one_core_failure_survives_many_successes(self):
        # T02, T13. No count of low-stakes deliveries offsets a failed hard condition.
        row = current()
        first = review(row)
        for i in range(60):
            row["claims"][str(i)] = dict(
                row["claims"]["cost"], text="另交付附件 " + str(i), importance=1, f=1
            )
        last = review(row)
        self.assertEqual(first["M"]["score"], last["M"]["score"])
        self.assertEqual(last["M"]["fulfillment"]["d4"], 4)
        self.assertEqual(first["clickbait"], last["clickbait"])

    def test_duplicate_claims_and_mixed_stages(self):
        # T03, T04. The host merges parent/child synonyms. Literal duplicates fail closed.
        row = current()
        row["claims"]["copy"] = copy.deepcopy(row["claims"]["cost"])
        with self.assertRaisesRegex(ValueError, "相同承诺"):
            review(row)
        for field, foreign in (("display", "B"), ("evidence", "T")):
            row = current()
            row["claims"]["cost"][field].append(foreign)
            with self.assertRaisesRegex(ValueError, "只能引用"):
                review(row)

    def test_reword_and_move(self):
        # T05, T06. With the same meaning and visibility the M axis is unchanged.
        row = current()
        expected = review(row)["M"]
        row["sources"]["T"].update(quote="面向全体用户免费开放全部功能", at="首张封面")
        row["scope"]["sensory"] = "checked"
        self.assertEqual(review(row)["M"], expected)

    def test_no_new_risk_when_evidence_is_lost(self):
        # T07, T16, T19. A possible full review must lie in the earlier interval.
        for key in ("A", "B", "E", "F", "H", "J", "V", "P"):
            row = current(key)
            full = review(row)
            row["scope"].update(
                content_complete=False, pending=[dict(axis="M", state="missing", reason="末段待核")]
            )
            partial = review(row)
            self.assertIsNone(partial["CBI"])
            self.assertLessEqual(partial["CBI_bounds"][0], full["CBI"])
            self.assertGreaterEqual(partial["CBI_bounds"][1], full["CBI"])
            self.assertIs(partial["clickbait"], True if full["clickbait"] else None)
            row["issues"].clear()
            row.pop("joint", None)
            for claim in row["claims"].values():
                claim.pop("count", None)
                claim.pop("evidence", None)
                claim["f"] = None
            self.assertIsNone(review(row)["M"]["verdict"])

    def test_separation_across_source_identity_and_modes(self):
        # T08, T09, T17, T18.
        row = json.loads((SKILL / "references/timeline.json").read_text(encoding="utf8"))["before"]
        standard = copy.deepcopy(row)
        del standard["verification"], standard["sources"]["X"]
        standard["mode"] = "standard"
        baseline = review(standard)
        for kind in ("S01", "S02", "S08", "S09", "S10"):
            row["verification"]["origins"]["X"].update(
                source_type=kind, quality=[0, 0, 0, 0, 0, None]
            )
            row["verification"]["checks"]["p"]["links"]["X"]["direction"] = "refute"
            result = review(row)
            self.assertEqual(result["category"], baseline["category"])
            self.assertEqual(result["CBI"], baseline["CBI"])

    def test_version_and_execution_parity(self):
        # T10, T12, T14, T21.
        for key, old in EXAMPLES.items():
            a, b = review(old), review(current(key))
            self.assertEqual(b, review(copy.deepcopy(current(key))))
            for field in ("I", "M", "category", "clickbait", "CBI", "CBI_bounds"):
                self.assertEqual(a[field], b[field])
            if b["CBI"] is not None:
                self.assertEqual(b["CBI"], max(b["I"]["score"], b["M"]["score"]))
            record = b["evidence"]
            for issue in record["issues"].values():
                for ref in issue["refs"]:
                    self.assertTrue(record["sources"][ref]["at"])
                self.assertTrue(issue["claims"])
                self.assertTrue(issue["impact"])

    def test_classification_independent_of_severity(self):
        # T15. Vary magnitudes without changing the stated practical effect.
        for key, issue in [("B", "price"), ("H", "count")]:
            row = current(key)
            categories = set()
            scores = set()
            for magnitude in range(1, 5):
                row["issues"][issue]["deviation"] = magnitude
                outcome = review(row)
                categories.add(outcome["category"])
                scores.add(outcome["M"]["score"])
            self.assertEqual(len(categories), 1)
            self.assertGreater(len(scores), 1)

    def test_batch_recovers_after_invalid_unicode_and_overflow(self):
        command = [
            sys.executable,
            "-B",
            "-S",
            str(SKILL / "scripts/detector.py"),
            "prepare",
            "--jsonl",
        ]
        rows = [
            r'{"id":"\ud800","title":"x"}',
            r'{"id":"B","title":"x","body":1e999}',
            r'{"id":"C","title":"y"}',
        ]
        result = subprocess.run(
            command, input="\n".join(rows), capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 2)
        parsed = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([x["position"] for x in parsed[:2]], [1, 2])
        self.assertEqual(parsed[2]["id"], "C")
