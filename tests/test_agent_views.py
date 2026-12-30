"""Agent handoff contracts, including fail-closed binding and nullable decisions."""

import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/tiwenjing-clickbait"
sys.path.insert(0, str(SKILL / "scripts"))
from collect import collect
from detector import brief, dispatch, draft
from mcp_server import call_tool
from review import review


def read(name):
    return json.loads((SKILL / "references" / name).read_text(encoding="utf8"))


BIND = dict(entry="课程页", scope="题名与操作片段", observed_at="2026-10-09T12:30:00+08:00")


def prepared(**changes):
    return dict(id="x", title="导出示范", body="导出完成", bind={**BIND, **changes})


def annotated():
    r = draft(prepared())
    r.update(
        neutral="演示导出",
        answer="完成",
        readings=[dict(path="main", signals={})],
        claims=dict(
            c=dict(
                text="导出",
                path="main",
                importance=3,
                basis="explicit",
                display=["T"],
                evidence=["B"],
                f=1,
            )
        ),
    )
    r["scope"].update(pending=[], display_complete=True, content_complete=True)
    return r


def mark(finding="clear", refs=None):
    return dict(
        finding=finding, refs=["B"] if refs is None else refs, reason="复核了指定操作与结果"
    )


class AgentViews(unittest.TestCase):
    def test_defaults_and_strict_prepare(self):
        self.assertEqual(draft(dict(title="X", id="1"))["version"], "0.3")
        data = prepared(work="film", path="teach", origin="author")
        d = call_tool("clickbait_prepare", data)
        self.assertEqual(d, draft(data))
        self.assertEqual(d["binding"], dict(strict=True, work="film", entry="课程页", path="teach"))
        self.assertEqual(d["paths"]["teach"]["scope"], BIND["scope"])
        for v in d["sources"].values():
            self.assertEqual(
                (v["work"], v["origin"], v["path"], v["observed_at"]),
                ("film", "author", "teach", BIND["observed_at"]),
            )
        self.assertEqual([g["path"] for g in d["scope"]["pending"]], ["teach", "teach"])
        with self.assertRaises(ValueError):
            review(d)
        self.assertEqual(review(annotated())["CBI"], 0)

    def test_invalid_bind(self):
        for change in [
            dict(scope=""),
            dict(entry=None),
            dict(path=[]),
            dict(origin="unknown"),
            dict(work=False),
            dict(observed_at="2025-01-01T12:00:00"),
            dict(observed_at="now"),
            dict(strict=False),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                draft(prepared(**change))
        for value in [False, None, {}, "x"]:
            with self.assertRaises(ValueError):
                draft(dict(id="a", title="t", bind=value))

    def test_media_draft(self):
        with tempfile.TemporaryDirectory() as work:
            out = Path(work) / "result"
            args = dict(
                id="e",
                title="测试",
                entry="目录",
                bind=BIND,
                assets=[dict(id="cap", path="clip.srt", kind="captions", stage="content")],
            )
            with self.assertRaises(ValueError):
                collect(args, ROOT / "tests/fixtures", out)
            self.assertFalse(out.exists())
            args["bind"] = {k: v for k, v in BIND.items() if k != "entry"}
            collect(args, ROOT / "tests/fixtures", out)
            r = json.loads((out / "draft.json").read_text(encoding="utf8"))
            self.assertEqual(r["binding"]["entry"], "目录")
            self.assertTrue(r["binding"]["strict"])
            self.assertEqual(r["materials"]["cap"]["coverage"], "unseen")
            self.assertEqual(list(r["sources"]), ["T"])

    def test_parity_and_no_raw_text(self):
        for r in read("examples.json") + [read("binding.json"), annotated()]:
            for view in ["compact", "audit"]:
                out = dispatch("review", r, view)
                self.assertEqual(out, call_tool("clickbait_review", dict(record=r, view=view)))
                full = review(r)
                for k in (
                    "CBI",
                    "CBI_bounds",
                    "clickbait",
                    "category",
                    "status",
                    "complete",
                    "id",
                    "entry",
                ):
                    self.assertEqual(full[k], out[k])
                for k in "IM":
                    self.assertIs(full[k]["verdict"], out[k])
                self.assertEqual(out["grade"], full["M"]["confirmed_grade"])
                self.assertNotIn("evidence", out)
                self.assertNotIn("answer", out)
                self.assertNotIn('"quote"', json.dumps(out))
                self.assertNotIn('"reason"', json.dumps(out))
            self.assertEqual(call_tool("clickbait_review", dict(record=r)), full)
        rows = [dispatch("review", r, "compact") for r in read("examples.json")]
        self.assertTrue(rows[6]["clickbait"])
        self.assertIsNone(rows[6]["category"])
        self.assertIsNone(rows[6]["CBI"])
        self.assertEqual(rows[7]["grade"], 2)
        self.assertFalse(rows[7]["clickbait"])

    def test_short_views(self):
        for r in read("examples.json") + [read("binding.json"), annotated()]:
            compact = dispatch("review", r, "compact")
            for name in ("summary", "triage"):
                out = dispatch("review", r, name)
                self.assertEqual(out, call_tool("clickbait_review", dict(record=r, view=name)))
                self.assertTrue(out["label"])
                self.assertNotIn('"quote":', json.dumps(out))
                self.assertNotIn("neutral", out)
                for k, v in compact.items():
                    if k not in ("view", "pending"):
                        self.assertEqual(out[k], v)
                if name == "triage":
                    self.assertNotIn("answer", out)
                    self.assertNotIn('"reason":', json.dumps(out))
                else:
                    self.assertEqual(out["answer"], r["answer"])
                    self.assertEqual(out["pending"], r["scope"]["pending"])
                    self.assertEqual(
                        out["locations"], {k: v["at"] for k, v in r["sources"].items()}
                    )

    def test_summary_routing(self):
        samples = read("examples.json")
        hook = dispatch("review", samples[6], "summary")
        self.assertIn("分型待核", hook["label"])
        self.assertIsNone(hook["CBI"])
        self.assertIn("IM08", hook["edit_targets"][0])
        self.assertNotIn("issues", hook)
        self.assertEqual(hook["claim_refs"], {"cost": []})
        moderate = dispatch("review", samples[7], "summary")
        self.assertFalse(moderate["clickbait"])
        self.assertIn("M2", moderate["label"])
        self.assertEqual(moderate["counts"]["list"]["valid"], 7)
        self.assertIn("correction", moderate["issues"]["count"])
        self.assertNotIn("edit_targets", moderate)

    def test_unknown_and_reverse(self):
        x = read("examples.json")[6]
        x["readings"] = [{"signals": {}}]
        out = dispatch("review", x, "triage")
        self.assertIsNone(out["clickbait"])
        self.assertIn("总判待核", out["label"])
        x = read("examples.json")[1]
        x["scope"]["pending"] = [dict(axis="I", state="disputed", reason="缺相关引语上下文")]
        x["readings"] = [{"signals": {}}]
        out = dispatch("review", x, "triage")
        self.assertIsNone(out["I"])
        self.assertTrue(out["M"])
        self.assertIn("过度诱导待核", out["label"])

    def test_summary_paths(self):
        x = read("binding.json")
        out = dispatch("review", x, "summary")
        self.assertEqual(out["source_paths"], {k: v["path"] for k, v in x["sources"].items()})
        self.assertEqual(out["D6_by_path"], {"demo": 0, "extra": 4})

    def test_audience_parity(self):
        for r in read("examples.json") + [read("binding.json"), annotated()]:
            full = review(r)
            for view in ("reader", "creator"):
                out = dispatch("review", r, view)
                self.assertEqual(out, call_tool("clickbait_review", dict(record=r, view=view)))
                for key in (
                    "id",
                    "answer",
                    "clickbait",
                    "status",
                    "category",
                    "CBI",
                    "CBI_bounds",
                    "pending",
                    "complete",
                ):
                    self.assertEqual(out[key], full[key])
                for key in "IM":
                    self.assertEqual(out[key], full[key]["verdict"])
                    self.assertEqual(out["scores"][key], full[key]["score"])
                self.assertNotIn('"quote"', json.dumps(out))
                self.assertEqual(set(out["locations"]), set(r["sources"]))
                self.assertEqual("neutral" in out, view == "creator")
                for k, i in out["issues"].items():
                    self.assertEqual(
                        "correction" in i, view == "creator" and "correction" in r["issues"][k]
                    )
                self.assertEqual(
                    [q["levels"] for q in out["readings"]],
                    [q["levels"] for q in full["I"]["readings"]],
                )

    def test_audience_details(self):
        r = annotated()
        r["rechecks"] = {"c": mark()}
        self.assertEqual(dispatch("review", r, "reader")["rechecks"], r["rechecks"])
        a = dispatch("review", read("binding.json"), "reader")
        self.assertEqual(a["D6_by_path"], {"demo": 0, "extra": 4})
        self.assertIn("label", a["av_checks"])
        samples = read("examples.json")
        self.assertEqual(
            dispatch("review", samples[7], "reader")["checks"]["list"]["count"]["valid"], 7
        )
        self.assertEqual(
            dispatch("review", samples[9], "creator")["locations"]["C"]["at"], "封面中央"
        )
        self.assertEqual(
            call_tool("clickbait_guide", dict(topic="start"))["text"],
            (SKILL / "SKILL.md").read_text(),
        )

    def test_audience_batch(self):
        r = read("examples.json")
        cli = [sys.executable, "-B", "-S", str(SKILL / "scripts/detector.py")]
        for view in ("reader", "creator", "summary", "triage"):
            run = subprocess.run(
                [*cli, "review", "--jsonl", "--" + view],
                input="\n".join(map(json.dumps, [r[6], {"id": "bad"}, r[1]])),
                text=True,
                capture_output=True,
            )
            self.assertEqual(run.returncode, 2)
            a, b, c = map(json.loads, run.stdout.splitlines())
            self.assertIsNone(a["CBI"])
            self.assertEqual(b["position"], 2)
            self.assertEqual(c, dispatch("review", r[1], view))
        for args in (["prepare", "--reader"], ["review", "--creator", "--compact"]):
            self.assertEqual(
                subprocess.run([*cli, *args], input=b"", capture_output=True).returncode, 2
            )

    def test_invalid_views(self):
        for v in (None, True, {}, "short"):
            with self.assertRaises(ValueError):
                call_tool("clickbait_review", dict(record=annotated(), view=v))

    def test_recheck_keeps_decision(self):
        r = annotated()
        old = review(deepcopy(r))
        self.assertEqual(dispatch("review", r, "compact")["recheck_due"], ["c"])
        r["rechecks"] = dict(c=mark())
        new = review(r)
        self.assertEqual(
            {k: v for k, v in old.items() if k != "evidence"},
            {k: v for k, v in new.items() if k != "evidence"},
        )
        audit = dispatch("review", r, "audit")
        self.assertFalse(audit["recheck_due"])
        self.assertEqual(audit["claims"]["c"]["checked_refs"], ["B"])

    def test_recheck_rejections(self):
        for bad in (
            mark("conflict"),
            mark("open"),
            mark("xxx"),
            mark(refs=["T"]),
            mark(refs=["x"]),
            mark(refs=[]),
            mark(refs=["B", "B"]),
            dict(mark(), reason=""),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                review(dict(annotated(), rechecks=dict(c=bad)))
        with self.assertRaises(ValueError):
            review(dict(annotated(), rechecks={"other": mark()}))
        r = annotated()
        r["binding"]["strict"] = False
        with self.assertRaises(ValueError):
            review(dict(r, rechecks=dict(c=mark())))

    def test_conflict_needs_corresponding_issue(self):
        r = annotated()
        r["claims"]["c"]["f"] = 0
        r["sources"]["B"]["quote"] = "仅预览，不提供导出"
        r["issues"] = dict(
            gap=dict(
                kind="conflict",
                claims=["c"],
                refs=["B"],
                deviation=4,
                impact={"J1": 3},
                correction="仅演示预览",
                reason="不支持导出",
                core_effect="无法取回文件",
            )
        )
        r["rechecks"] = dict(c=mark("conflict"))
        self.assertTrue(dispatch("review", r, "compact")["M"])
        for bad in (mark("clear"), mark("conflict", ["T"])):
            with self.assertRaises(ValueError):
                review(dict(r, rechecks=dict(c=bad)))

    def test_unknown_and_pending_scope(self):
        r = annotated()
        r["claims"]["c"]["f"] = None
        r["claims"]["c"].pop("evidence")
        r["scope"].update(
            content_complete=False,
            pending=[dict(axis="M", state="missing", reason="未取得结果", path="main")],
        )
        r["rechecks"] = dict(c=mark("open", ["T"]))
        out = dispatch("review", r, "compact")
        self.assertEqual(out["recheck_due"], ["c"])
        for k in ("M", "grade", "CBI", "D6"):
            self.assertIsNone(out[k])
        r["paths"]["extra"] = dict(parent="main", label="extra", scope="无关")
        r["scope"]["pending"][0]["path"] = "extra"
        with self.assertRaises(ValueError):
            review(r)

    def test_scoped_review_and_paths(self):
        r = read("binding.json")
        data = dispatch("review", r, "audit")
        self.assertEqual(data["av_states"]["label"], "reachable")
        self.assertIsNone(data["D6"])
        self.assertEqual(data["D6_by_path"], dict(demo=0, extra=4))
        self.assertIsNone(data["sources"]["V"]["correction_reachable"])
        r["claims"]["export"]["path"] = "demo"
        r["sources"]["T"]["path"] = "demo"
        r["rechecks"] = dict(export=mark("explained", ["D", "A"]))
        self.assertFalse(dispatch("review", r, "audit")["recheck_due"])
        r["rechecks"]["export"]["refs"].append("E")
        with self.assertRaisesRegex(ValueError, "跨路径"):
            review(r)
        r["rechecks"]["export"]["refs"].remove("E")
        r["sources"]["A"]["correction"]["reachable"] = False
        with self.assertRaisesRegex(ValueError, "不可达"):
            review(r)

    def test_cli_isolation(self):
        rows = [annotated(), draft(prepared()), annotated()]
        cmd = [sys.executable, "-B", "-S", str(SKILL / "scripts/detector.py"), "review"]
        for view in ("compact", "audit"):
            p = subprocess.run(
                cmd + ["--" + view, "--jsonl", "-"],
                text=True,
                capture_output=True,
                input="".join(json.dumps(r) + "\n" for r in rows),
            )
            self.assertEqual(p.returncode, 2)
            first, bad, last = map(json.loads, p.stdout.splitlines())
            self.assertEqual(first, last)
            self.assertEqual(first, dispatch("review", rows[0], view))
            self.assertEqual(bad["position"], 2)
        for flags in [
            ["review", "--compact", "--brief"],
            ["prepare", "--audit"],
            ["review", "--compact", "--audit"],
        ]:
            self.assertEqual(
                subprocess.run(cmd[:-1] + flags, capture_output=True, input=b"").returncode, 2
            )

    def test_alternative_readings(self):
        r = read("examples.json")[4]
        r["readings"].append(dict(signals={}))
        r["scope"]["pending"].append(dict(axis="I", state="disputed", reason="有两种解释"))
        view = dispatch("review", r, "audit")
        self.assertIsNone(view["I"])
        self.assertTrue(view["readings"][0]["paths"])
        self.assertFalse(view["readings"][1]["paths"])
        with redirect_stdout(StringIO()) as log:
            brief(review(r))
        self.assertIn("解释 2", log.getvalue())
        self.assertIn("各解释汇总 I 未知", log.getvalue())

    def test_documented_partial_inputs(self):
        guide = (SKILL / "references/format.md").read_text(encoding="utf8")

        def fragment(heading):
            return json.loads(
                guide.split("## " + heading + "\n", 1)[1].split("```text", 1)[1].split("```", 1)[0]
            )

        self.assertTrue(draft(fragment("严格草稿"))["binding"]["strict"])
        r = read("binding.json")
        r.update(fragment("复核记录"))
        self.assertFalse(dispatch("review", r, "compact")["recheck_due"])

    def test_partial_list_cannot_clear(self):
        r = annotated()
        c = r["claims"]["c"]
        c.update(f=None, count=dict(total=3, valid=1, unknown=1))
        r["scope"].update(
            content_complete=False, pending=[dict(axis="M", state="missing", reason="清单少一项")]
        )
        r["rechecks"] = dict(c=mark("open"))
        self.assertEqual(dispatch("review", r, "compact")["recheck_due"], ["c"])
        r["rechecks"]["c"] = mark("clear")
        with self.assertRaises(ValueError):
            review(r)
        c["count"]["unknown"] = 0
        with self.assertRaises(ValueError):
            review(r)
        c["count"]["valid"] = 3
        self.assertEqual(dispatch("review", r, "compact")["recheck_due"], [])
