import copy
import itertools
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/tiwenjing-clickbait"
sys.path.insert(0, str(SKILL / "scripts"))
from detector import draft
from induction import ANCHORS, score
from review import fuse, review

EXAMPLES = json.loads((SKILL / "references/examples.json").read_text(encoding="utf8"))


def case(key="A"):
    return copy.deepcopy(next(x for x in EXAMPLES if x["id"] == key))


def signal(anchor, **extra):
    return dict(anchor=anchor, refs=["T"], reason="模拟已核语义", **extra)


def pending(axis, state="missing"):
    return dict(axis=axis, state=state, reason="待查完整语境")


def combo(signals):
    return dict(
        signals=signals,
        separation="可双向移除，作用不同",
        combination=dict(impact="none", reason="未形成组合影响"),
    )


class Rules(unittest.TestCase):
    def test_decisive_changes_only_classification(self):
        item = case()
        cue = signal("hide_key")
        item["readings"] = [dict(signals={"IM01": cue})]
        baseline = review(item)
        cue["decisive"] = dict(kind="hook", control="补回服务种类，保留城市名单")
        current = review(item)
        self.assertFalse(baseline["I"]["verdict"])
        self.assertTrue(current["I"]["verdict"])
        self.assertEqual(current["I"]["readings"][0]["paths"], ["D"])
        self.assertEqual(current["I"]["score"], 50)
        for field in ("M", "CBI", "CBI_bounds"):
            self.assertEqual(baseline[field], current[field])
        self.assertEqual(current["category"], "诱导型")

    def test_gate_requires_same_scope(self):
        item = case("B")
        cue = signal(
            "hide_key", decisive=dict(kind="gate", control="补回不可绕开费用", evidence=["B"])
        )
        item["readings"] = [dict(signals={"IM01": cue})]
        self.assertEqual(review(item)["category"], "复合型")
        for evidence in (None, [], ["T"], ["B", "T"], ["missing"]):
            cue["decisive"]["evidence"] = evidence
            with self.assertRaises(ValueError):
                review(item)

    def test_no_decisive_shortcut(self):
        for key, anchor, proof in [
            ("IM01", "blur_key", dict(kind="hook", control="对照")),
            ("IM02", "mismatch", dict(kind="hook", control="对照")),
            ("IM01", "hide_key", dict(kind="hook", control=" ")),
            ("IM01", "hide_key", dict(kind="hook", control="对照", evidence=["B"])),
            ("IM01", "hide_key", dict(kind="other", control="对照")),
            ("IM01", "hide_key", True),
        ]:
            item = case()
            item["readings"] = [dict(signals={key: signal(anchor, decisive=proof)})]
            with self.subTest(proof=proof), self.assertRaises(ValueError):
                review(item)

    def test_decisive_uncertainty(self):
        item = case("G")
        cue = signal("hide_key", decisive=dict(kind="hook", control="保留悬念，补齐对象"))
        item["readings"] = [dict(signals={"IM01": cue})]
        y = review(item)
        self.assertTrue(y["clickbait"])
        self.assertIsNone(y["CBI"])
        item["scope"]["pending"].append(pending("I"))
        item["readings"].append(dict(signals={}))
        self.assertIsNone(review(item)["I"]["verdict"])
        item["scope"]["display_complete"] = False
        with self.assertRaises(ValueError):
            review(item)

    def test_decisive_sibling_rejected(self):
        item = json.loads((SKILL / "references/binding.json").read_text())
        cue = signal("hide_key", decisive=dict(kind="gate", control="补齐成本", evidence=["D"]))
        item["sources"]["cover"] = dict(item["sources"]["T"], path="demo")
        cue["refs"] = ["cover"]
        item["readings"] = [dict(path="demo", signals={"IM01": cue})]
        self.assertTrue(review(item)["I"]["verdict"])
        cue["decisive"]["evidence"] = ["E"]
        with self.assertRaises(ValueError):
            review(item)

    def test_examples(self):
        expected = [
            ("未构成标题党", 0),
            ("误导型", 85),
            ("未构成标题党", 30),
            ("未构成标题党", 0),
            ("诱导型", 70),
            ("复合型", 85),
            (None, None),
            ("未构成标题党", 45),
            ("误导型", 85),
            ("误导型", 85),
            ("误导型", 85),
        ]
        results = [review(row) for row in EXAMPLES]
        self.assertEqual([(r["category"], r["CBI"]) for r in results], expected)
        self.assertTrue(results[6]["clickbait"])
        self.assertEqual(results[7]["M"]["confirmed_grade"], 2)
        self.assertEqual(results[8]["M"]["issues"]["power"]["absorbed_by"], "budget")
        self.assertEqual(results[10]["M"]["fulfillment"]["checked_percent"], 50)

    def test_no_keyword_matching(self):
        for raw in json.loads((ROOT / "research/cases.json").read_text(encoding="utf8")):
            row = draft(raw)
            self.assertEqual(row["sources"], case(raw["id"])["sources"])
            with self.assertRaises(ValueError):
                review(row)

    def test_three_by_three(self):
        for i, m in itertools.product([True, False, None], repeat=2):
            data = case("F" if m else "E")
            if not i:
                data["readings"] = [dict(signals={})]
            if i is None:
                data["scope"]["pending"].append(pending("I"))
            if m is None:
                data["scope"]["pending"].append(pending("M"))
            res = review(data)
            self.assertIs(res["I"]["verdict"], i)
            self.assertIs(res["M"]["verdict"], m)
            self.assertIs(res["clickbait"], True if i or m else None if None in (i, m) else False)
            self.assertEqual(res["category"] is None, None in (i, m))

    def test_severity_is_not_a_classifier(self):
        data = case()
        data["readings"] = [dict(signals={"IM02": signal("dominate", standalone=False)})]
        res = review(data)
        self.assertEqual(res["I"]["score"], 70)
        self.assertIs(res["clickbait"], False)

    def test_counts_do_not_prove_joint_effect(self):
        data = case()
        signals = {
            "IM04": signal("miss_gain"),
            "IM05": signal("scarce"),
            "IM06": signal("prestige"),
        }
        entry = combo(signals)
        data["readings"] = [entry]
        self.assertIs(review(data)["clickbait"], False)
        self.assertEqual(review(data)["I"]["score"], 40)
        entry["combination"] = dict(
            impact="IA2",
            reason="两种压力要求立即行动",
            remove={"IM04": "消除损失", "IM05": "消除紧迫性"},
        )
        r = review(data)["I"]
        self.assertEqual(r["score"], 60)
        self.assertEqual(r["readings"][0]["paths"], ["C"])
        self.assertEqual(r["readings"][0]["d1"], [0, 0, 0, 2])
        entry["combination"]["remove"].pop("IM04")
        with self.assertRaises(ValueError):
            review(data)

    def test_strong_same_dimension_and_explanations(self):
        data = case()
        strong = combo({"IM04": signal("threat"), "IM05": signal("rush")})
        data["readings"] = [strong]
        self.assertEqual(review(data)["I"]["readings"][0]["paths"], ["B"])
        data["readings"].append(case("E")["readings"][0])
        data["scope"]["pending"] = [pending("I", "disputed")]
        self.assertTrue(review(data)["clickbait"])
        self.assertEqual(review(data)["I"]["bounds"], [60, 70])
        data["readings"].append(dict(signals={}))
        self.assertIsNone(review(data)["clickbait"])
        self.assertEqual(review(data)["status"], "存在争议")
        self.assertIsNone(review(data)["CBI"])

    def test_no_merging_incompatible_readings(self):
        data = case()
        data["scope"]["pending"] = [pending("I", "disputed")]
        data["readings"] = [
            dict(signals={"IM02": signal("mismatch")}),
            dict(signals={"IM03": signal("absolute")}),
        ]
        self.assertIs(review(data)["I"]["verdict"], False)

    def test_remove_material(self):
        data = case("V")
        data["scope"].update(
            display_complete=False, sensory="missing", pending=[pending("I"), pending("M")]
        )
        data["issues"].clear()
        data["claims"].clear()
        del data["sources"]["C"]
        r = review(data)
        self.assertIsNone(r["clickbait"])
        self.assertIsNone(r["CBI"])
        self.assertEqual(r["I"]["bounds"], [0, 100])
        self.assertIsNone(r["I"]["readings"][0]["d1"][-1])
        self.assertIsNone(r["M"]["fulfillment"]["coverage"])

    def test_partial_list(self):
        data = case("H")
        data["claims"]["list"]["count"].update(valid=8, unknown=1)
        data["scope"]["pending"] = [pending("M")]
        data["issues"].clear()
        r = review(data)
        self.assertIsNone(r["clickbait"])
        self.assertEqual(r["M"]["fulfillment"]["bounds"], [80, 90])
        self.assertEqual(r["M"]["fulfillment"]["coverage"], 90)
        self.assertEqual(r["M"]["fulfillment"]["checked_percent"], 88.8889)

    def test_confirmed_part(self):
        row = case("B")
        row["scope"]["pending"] = [pending("M", "suspected")]
        r = review(row)
        self.assertTrue(r["clickbait"])
        self.assertEqual(r["M"]["bounds"], [85, 92.65])
        self.assertIsNone(r["CBI"])

    def test_technical(self):
        row = case("B")
        row["issues"]["price"]["impact"] = {"J3": 1}
        r = review(row)
        self.assertIs(r["clickbait"], False)
        self.assertEqual(r["M"]["score"], 29)

    def test_quick_internal_contradiction(self):
        row = case("G")
        row["sources"]["C"] = dict(stage="display", at="卡片下方", quote="第八天必须付费")
        row["issues"] = case("B")["issues"]
        row["issues"]["price"].update(kind="entry", refs=["C"])
        self.assertTrue(review(row)["M"]["verdict"])
        row["issues"]["price"]["refs"] = ["T"]
        with self.assertRaises(ValueError):
            review(row)

    def test_missing_not_proven(self):
        row = case("B")
        row["scope"].update(content_complete=False, pending=[pending("M")])
        row["issues"]["price"]["kind"] = "missing"
        with self.assertRaises(ValueError):
            review(row)

    def test_invalid_inputs(self):
        for change in [
            lambda x: x["issues"].update(copy=x["issues"]["price"]),
            lambda x: x["issues"]["price"].update(refs=["bad"]),
            lambda x: x["issues"]["price"].update(refs=["T"]),
            lambda x: x["claims"]["cost"].update(importance=True),
            lambda x: x["claims"]["cost"].update(f=None),
            lambda x: x["issues"].clear(),
            lambda x: x.update(version="other"),
            lambda x: x.update(mode="quick"),
            lambda x: x.update(mode="deep"),
            lambda x: x["readings"][0]["signals"].update(IM01=signal("condemn")),
            lambda x: x["readings"][0]["signals"].update(IM08=signal("condemn")),
        ]:
            row = case("B")
            change(row)
            with self.assertRaises(ValueError):
                review(row)

    def test_d6_independent(self):
        row = case()
        row.update(consumption=dict(level=4, refs=["B"], reason="重复索要转发"))
        self.assertEqual(review(row)["CBI"], 0)
        self.assertIs(review(row)["clickbait"], False)

    def test_combination_overlap(self):
        row = case("J")
        row["joint"]["other"] = row["joint"]["budget"]
        with self.assertRaises(ValueError):
            review(row)

    def test_old_example(self):
        levels = dict(zip(["IM01", "IM02", "IM03", "IM04", "IM09"], [2, 3, 3, 2, 3]))
        self.assertEqual(
            score(levels, True, False), dict(base=62.5, score=75, d1=[2, 3, 3, 2, 3], floor=75)
        )
        self.assertEqual(fuse([dict(grade=3, score=85)] * 2), (3, 90.1))

    def test_monotonicity(self):
        for grade, choices, cap in [
            (1, [5, 10, 15, 29], 29),
            (2, [30, 45, 50, 59], 59),
            (3, [60, 65, 70, 85], 92.65),
        ]:
            for seq in itertools.product(choices, repeat=4):
                items = [dict(grade=grade, score=k) for k in seq]
                self.assertLessEqual(fuse(items)[1], cap)
                self.assertEqual(fuse(items), fuse(list(reversed(items))))
                for n in range(4):
                    self.assertGreaterEqual(fuse(items[: n + 1])[1], fuse(items[:n])[1])

    def test_levels_bounded(self):
        self.assertEqual(len(ANCHORS), 9)
        for sensory in (True, False):
            for seq in itertools.product(range(5), repeat=4 + sensory):
                levels = dict(zip(["IM01", "IM02", "IM03", "IM04", "IM09"], seq))
                result = score(levels, sensory, False)
                self.assertTrue(0 <= result["base"] <= result["score"] <= 100)

    def test_d4_boundary_and_core_override(self):
        for valid, expected in [(100, 0), (95, 0), (80, 1), (60, 2), (30, 3), (29, 4)]:
            row = case("H")
            row["claims"]["list"]["count"].update(total=100, valid=valid)
            if valid == 100:
                row["issues"].clear()
            self.assertEqual(review(row)["M"]["fulfillment"]["d4"], expected)
        row = case("B")
        row["claims"]["cost"]["f"] = 0.90
        self.assertEqual(review(row)["M"]["fulfillment"]["d4"], 3)
        self.assertEqual(review(case("P"))["M"]["fulfillment"]["d4"], 3)
        self.assertIsNone(review(case("G"))["M"]["fulfillment"]["d4"])

    def test_documented_records(self):
        import re

        guide = (SKILL / "references/format.md").read_text(encoding="utf8")
        results = [review(json.loads(raw)) for raw in re.findall(r"```json(.*?)```", guide, re.S)]
        self.assertEqual([r["clickbait"] for r in results], [True, None])
        self.assertEqual(results[1]["status"], "证据不足")

    def test_all_anchor_codes(self):
        for mechanism, names in ANCHORS.items():
            for anchor, level in names.items():
                row = case()
                row["scope"]["sensory"] = "checked"
                flags = {"standalone": True} if level == 4 else {}
                row["readings"] = [dict(signals={mechanism: signal(anchor, **flags)})]
                out = review(row)
                self.assertEqual(out["I"]["readings"][0]["levels"][mechanism], level)
                self.assertIs(out["clickbait"], level == 4)

    def test_external_only_is_not_evidence_of_misleading(self):
        row = case("B")
        row.update(mode="deep")
        row["sources"]["ext"] = dict(stage="external", at="官方定价", quote="付费")
        row["issues"]["price"]["refs"] = ["ext"]
        with self.assertRaises(ValueError):
            review(row)

    def test_noncore_must_be_explicit(self):
        row = case("B")
        row["claims"]["cost"].update(importance=2)
        self.assertTrue(review(row)["clickbait"])
        row["claims"]["cost"].update(basis="strong_implicit", why="假定隐含")
        with self.assertRaises(ValueError):
            review(row)

    def test_cli_documented_jsonl_order(self):
        command = [sys.executable, "-B", "-S", str(SKILL / "scripts/detector.py")]
        batch = "\n".join(json.dumps(case(k)) for k in ("A", "B"))
        (ROOT / "tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as work:
            path = Path(work) / "中文 批量.jsonl"
            path.write_text(batch, encoding="utf8")
            for args in (
                ["review", "--jsonl", "-"],
                ["review", "--jsonl", str(path)],
                ["review", str(path), "--jsonl"],
                ["--jsonl", "review", "-"],
            ):
                with self.subTest(args=args):
                    p = subprocess.run(command + args, input=batch, text=True, capture_output=True)
                    self.assertEqual(p.returncode, 0, p.stderr)
                    results = [json.loads(s) for s in p.stdout.splitlines()]
                    self.assertEqual(results, [review(case(k)) for k in ("A", "B")])

    def test_cli_error_isolation(self):
        command = [sys.executable, "-B", str(SKILL / "scripts/detector.py"), "review", "--jsonl"]
        text = "\n".join(
            [json.dumps(case()), '{"id":"bad","id":"duplicate"}', "null", json.dumps(case("B"))]
        )
        proc = subprocess.run(command, input=text, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)
        rows = list(map(json.loads, proc.stdout.splitlines()))
        self.assertEqual(
            [rows[0]["id"], rows[1]["position"], rows[2]["position"], rows[3]["id"]],
            ["A", 2, 3, "B"],
        )

    def test_brief_separates_count_and_coverage(self):
        data = case("H")
        data["scope"]["pending"] = [pending("M")]
        data["issues"].clear()
        data["claims"]["list"]["text"] = "可区分的演示"
        for triple, tally, bounds, checked in (
            ((32, 29, 3), "已核符合 29 项，已核不符 0 项，待核 3 项", "[90.625, 100.0]", "100.0%"),
            ((10, 8, 1), "已核符合 8 项，已核不符 1 项，待核 1 项", "[80.0, 90.0]", "88.8889%"),
            ((12, 0, 12), "共 12 项，全部待核", "[0.0, 100.0]", "未知"),
        ):
            with self.subTest(counts=triple):
                n, v, u = triple
                data["claims"]["list"]["count"] = dict(total=n, valid=v, unknown=u)
                p = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "-S",
                        str(SKILL / "scripts/detector.py"),
                        "review",
                        "--jsonl",
                        "--brief",
                        "-",
                    ],
                    input=json.dumps(data),
                    text=True,
                    capture_output=True,
                    check=True,
                )
                self.assertIn(tally, p.stdout)
                self.assertIn("整体兑现范围(%) " + bounds, p.stdout)
                self.assertIn("仅已核部分兑现率 " + checked, p.stdout)
                self.assertLess(p.stdout.index(tally), p.stdout.index("仅已核部分兑现率"))
                if u == n:
                    self.assertNotIn("已核符合 0 项", p.stdout)


if __name__ == "__main__":
    unittest.main()
