"""Offline precommitment checks. Legacy reviews remain independently valid."""

import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/tiwenjing-clickbait"
sys.path.insert(0, str(SKILL / "scripts"))
from detector import dispatch
from mcp_server import call_tool
from review import review


def example():
    return json.loads((SKILL / "references/annotation.json").read_text())


def run(row):
    return dispatch("annotate", row)


class Annotation(unittest.TestCase):
    def test_frozen_projection_no_leak(self):
        p = example()["plan"]
        out = run(dict(plan=p))
        self.assertEqual(out["plan"], p)
        c = out["claims"]["export"]
        self.assertEqual(set(c), set("text basis importance path display".split()))
        self.assertFalse({"result", "CBI", "routes"} & out.keys())
        self.assertEqual(call_tool("clickbait_annotate", dict(plan=p)), out)
        self.assertTrue(call_tool("clickbait_guide", dict(topic="annotation"))["text"])

    def test_ordinary_review_exactly_preserved(self):
        x = example()
        raw = deepcopy(x)
        out = run(x)
        self.assertEqual(out, call_tool("clickbait_annotate", x))
        self.assertEqual(out["result"], review(x["record"]))
        self.assertEqual(x, raw)
        self.assertEqual(out["result"]["D6_by_path"]["extra"]["level"], 4)

    def test_partial_evidence_preserves_known_decision(self):
        path = SKILL.parents[1] / "docs/examples/partial-review.json"
        row = json.loads(path.read_text(encoding="utf-8"))
        full = run(row)["result"]
        self.assertEqual(full["M"]["fulfillment"]["pending"], ["list"])
        self.assertEqual(full["M"]["confirmed_grade"], 3)
        self.assertEqual(full["CBI_bounds"], [85, 92.65])
        self.assertIsNone(full["CBI"])
        self.assertIsNone(full["D6"])
        for view in ("summary", "reader", "audit", "creator", "triage", "compact"):
            request = dict(row, view=view)
            reply = run(request)
            self.assertEqual(reply, call_tool("clickbait_annotate", request))
            result = reply["result"]
            self.assertIs(result["clickbait"], True)
            self.assertIs(result["M"], True)
            self.assertIs(result["complete"], False)
            self.assertEqual(result["CBI_bounds"], full["CBI_bounds"])
            self.assertIsNone(result["CBI"])
            if view == "summary":
                self.assertEqual(result["claim_refs"], {"vote": ["C"], "list": []})
                self.assertEqual(result["recheck_due"], ["list"])
                self.assertEqual(result["route_limits"]["main"], row["routes"]["main"]["reason"])

    def test_partial_example_rejects_invented_process(self):
        path = SKILL.parents[1] / "docs/examples/partial-review.json"
        row = json.loads(path.read_text(encoding="utf-8"))
        row["routes"]["main"]["event"] = "regular"
        row["record"]["consumption"] = {
            "path": "main",
            "level": 0,
            "refs": ["C"],
            "reason": "未见拖延",
        }
        with self.assertRaisesRegex(ValueError, "局部观察不能填 D6 0"):
            run(row)

    def test_inherit_strict(self):
        x = example()
        expected = deepcopy(run(x))
        r = x["record"]
        x["inherit"] = True
        for k in ("entry", "neutral", "id", "version"):
            del r[k]
        del r["binding"]["entry"], r["binding"]["strict"]
        for v in r["paths"].values():
            del v["scope"]
        for v in r["sources"].values():
            del v["entry"], v["work"]
            if v["stage"] == "display":
                del v["quote"]
        for claim in r["claims"].values():
            for key in set(claim) - {"f", "evidence", "count"}:
                del claim[key]
        raw = deepcopy(x)
        self.assertEqual(run(x), expected)
        self.assertEqual(x, raw)
        for view in ("summary", "triage", "reader", "compact", "audit", "creator"):
            req = dict(x, view=view)
            out = run(req)
            self.assertEqual(set(out), {"id", "result"})
            self.assertEqual(out, call_tool("clickbait_annotate", req))
            value = out["result"]
            value.pop("route_limits", None)
            self.assertEqual(value, dispatch("review", expected["result"]["evidence"], view))

    def test_single_path_and_incomplete_route(self):
        x = example()
        r = x["record"]
        for obj in (x["plan"]["paths"], r["paths"], x["routes"]):
            del obj["demo"], obj["extra"]
        del r["av_checks"], r["path_consumption"], r["sources"]["E"]
        for source in r["sources"].values():
            source["path"] = "lesson"
        x["routes"]["lesson"]["refs"] = ["D"]
        full = deepcopy(run(x))
        del r["binding"]["path"], r["readings"][0]["path"]
        for source in r["sources"].values():
            del source["path"]
        with self.assertRaises(ValueError):
            run(x)
        self.assertEqual(run(dict(x, inherit=True)), full)
        short = run(dict(x, inherit=True, view="summary"))["result"]
        self.assertEqual(short["route_limits"], {"lesson": x["routes"]["lesson"]["reason"]})
        self.assertEqual(short["claim_refs"], {"export": ["D"]})
        self.assertIsNone(short["D6"])

    def test_inherit_cannot_hide_conflicts(self):
        for path, value in [
            (("entry",), "外部入口"),
            (("binding", "strict"), False),
            (("sources", "T", "quote"), "改题"),
            (("sources", "T", "entry"), "他处"),
            (("sources", "A", "work"), "其他作品"),
            (("paths", "demo", "scope"), "只看题名"),
            (("claims", "export", "text"), "改承诺"),
            (("claims", "export", "path"), "extra"),
        ]:
            x = dict(example(), inherit=True)
            row = x["record"]
            for k in path[:-1]:
                row = row[k]
            row[path[-1]] = value
            with self.assertRaises(ValueError, msg=str(path)):
                run(x)

    def test_inherit_requires_evidence(self):
        for key in ("quote", "at", "stage", "path", "observed_at", "origin"):
            x = dict(example(), inherit=True, view="summary")
            del x["record"]["sources"]["A"][key]
            with self.assertRaises(ValueError, msg=key):
                run(x)
        for extra in (dict(view="invalid"), dict(inherit=1)):
            with self.assertRaises(ValueError):
                run(dict(example(), **extra))
            with self.assertRaises(ValueError):
                run(dict(plan=example()["plan"], **extra))

    def test_empty_claims_reason(self):
        x = example()
        for d, key in [(x["plan"], "atoms"), (x["record"], "claims")]:
            d[key] = {}
            d["no_claims_reason"] = "仅招呼，无交付任务"
        x["record"]["rechecks"] = {}
        self.assertFalse(run(x)["result"]["evidence"]["claims"])
        del x["plan"]["no_claims_reason"]
        with self.assertRaises(ValueError):
            run(x)

    def test_freeze_rejects_unsupported_claims(self):
        for k, v in (
            ("importance", True),
            ("basis", "weak"),
            ("basis", "strong_implicit"),
            ("kind", "misc"),
            ("cue", "正文才有"),
            ("test", " "),
            ("display", ["D"]),
            ("path", "new"),
            ("f", 1),
        ):
            with self.subTest(k=k, v=v):
                p = example()["plan"]
                p["atoms"]["export"][k] = v
                with self.assertRaises(ValueError):
                    run(dict(plan=p))
        p = example()["plan"]
        p["atoms"]["dup"] = dict(p["atoms"]["export"], text="演示 导出")
        with self.assertRaises(ValueError):
            run(dict(plan=p))

    def test_freeze_rejects_drift(self):
        for key, value in [
            ("id", "new"),
            ("entry", "new"),
            ("neutral", "new"),
            ("claims", {}),
            ("rechecks", {}),
        ]:
            x = example()
            x["record"][key] = value
            with self.assertRaises(ValueError):
                run(x)
        for key, value in [
            ("importance", 2),
            ("display", ["A"]),
            ("text", "不同"),
            ("path", "demo"),
            ("basis", "strong_implicit"),
        ]:
            x = example()
            x["record"]["claims"]["export"][key] = value
            with self.assertRaises(ValueError):
                run(x)

    def test_path_or_source_changed(self):
        x = example()
        x["record"]["paths"]["extra"]["scope"] = "拿到资料"
        with self.assertRaises(ValueError):
            run(x)
        x = example()
        x["record"]["sources"]["T"]["quote"] = "改版"
        with self.assertRaises(ValueError):
            run(x)
        x = example()
        del x["routes"]["lesson"]
        with self.assertRaises(ValueError):
            run(x)
        x = example()
        x["record"]["binding"]["strict"] = False
        with self.assertRaises(ValueError):
            run(x)

    def test_no_zero_from_partial(self):
        x = example()
        x["routes"]["demo"]["coverage"] = "partial"
        with self.assertRaises(ValueError):
            run(x)
        x["record"]["path_consumption"].pop(0)
        x["routes"]["demo"]["event"] = "unknown"
        self.assertNotIn("demo", run(x)["result"]["D6_by_path"])

    def test_no_rating_from_missing(self):
        x = example()
        x["routes"]["extra"].update(coverage="none", event="unknown", refs=[])
        with self.assertRaises(ValueError):
            run(x)
        x["record"]["path_consumption"].pop()
        self.assertEqual(run(x)["result"]["CBI"], 0)

    def test_process_evidence_and_levels(self):
        for edit in [
            dict(event="regular"),
            dict(event="unknown"),
            dict(refs=["D", "E"]),
            dict(refs=["T"]),
            dict(refs=[]),
            dict(reason=""),
        ]:
            x = example()
            x["routes"]["extra"].update(edit)
            with self.assertRaises(ValueError):
                run(x)
        x = example()
        x["routes"]["extra"]["coverage"] = "partial"
        self.assertEqual(run(x)["result"]["D6_by_path"]["extra"]["level"], 4)

    def test_batch_failure_isolation(self):
        x = example()
        p = subprocess.run(
            [sys.executable, "-B", "-S", "scripts/detector.py", "annotate", "--jsonl", "-"],
            input="".join(
                json.dumps(row) + "\n"
                for row in [dict(plan=x["plan"]), dict(plan=x["plan"], record=x["record"]), x]
            ),
            text=True,
            cwd=SKILL,
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(p.returncode, 2)
        first, bad, last = map(json.loads, p.stdout.splitlines())
        self.assertEqual(bad["position"], 2)
        self.assertEqual(first["plan"], last["plan"])
        self.assertEqual(last, run(x))


def absence():
    path = SKILL.parents[1] / "docs/examples/partial-absence.json"
    return json.loads(path.read_text(encoding="utf8"))


class ScopedAbsence(unittest.TestCase):
    def test_specific_coverage_does_not_close_other_claim(self):
        row = absence()
        full = run(row)["result"]
        self.assertEqual(review(full["evidence"]), full)
        self.assertEqual(full["M"]["fulfillment"]["pending"], ["film"])
        self.assertEqual(full["CBI_bounds"], [85, 92.65])
        for view in ("summary", "reader", "creator", "audit", "compact", "triage"):
            req = dict(row, view=view)
            reply = run(req)
            self.assertEqual(reply, call_tool("clickbait_annotate", req))
            data = reply["result"]
            self.assertIs(data["M"], True)
            self.assertFalse(data["complete"])
            self.assertIsNone(data["CBI"])
            self.assertIsNone(data["D6"])
            if view in ("summary", "reader", "creator"):
                self.assertEqual(
                    data["issues"]["omission"]["absence_check"],
                    row["record"]["issues"]["omission"]["absence_check"],
                )

    def test_no_automatic_exception(self):
        for mutation in (
            None,
            {},
            {"complete": False},
            {"complete": 1},
            {"claim": "film"},
            {"scope": " "},
            {"new": 1},
        ):
            with self.subTest(mutation=mutation):
                row = absence()
                issue = row["record"]["issues"]["omission"]
                if mutation is None:
                    del issue["absence_check"]
                elif mutation:
                    issue["absence_check"].update(mutation)
                else:
                    issue["absence_check"] = mutation
                with self.assertRaises(ValueError):
                    run(row)

    def test_no_reuse_or_relabel(self):
        for change in (
            "multi",
            "conflict",
            "no_review",
            "unverified",
            "unsupported",
            "count",
            "complete",
            "quick",
            "wrong_path",
            "ungrounded",
        ):
            with self.subTest(change=change):
                row = absence()
                r = row["record"]
                issue = r["issues"]["omission"]
                if change == "multi":
                    issue["claims"].append("film")
                elif change == "conflict":
                    issue["kind"] = "conflict"
                elif change == "no_review":
                    del r["rechecks"]["months"]
                elif change == "unverified":
                    r["rechecks"]["months"]["finding"] = "open"
                elif change == "unsupported":
                    r["claims"]["months"]["f"] = None
                elif change == "count":
                    r["claims"]["months"].update(f=None, count=dict(total=1, valid=0, unknown=0))
                elif change == "complete":
                    r["scope"]["content_complete"] = True
                elif change == "quick":
                    r["mode"] = "quick"
                elif change == "wrong_path":
                    raw = run(row)["result"]["evidence"]
                    raw["paths"]["child"] = dict(parent="main", label="附件", scope="附件区")
                    raw["sources"]["C"]["path"] = "child"
                    with self.assertRaisesRegex(ValueError, "同路径"):
                        review(raw)
                    continue
                else:
                    r["sources"]["D"] = dict(r["sources"]["C"], at="无关片段")
                    issue["refs"] = ["D"]
                with self.assertRaises(ValueError):
                    run(row)

    def test_requires_strict_binding_and_separate_gap(self):
        row = run(absence())["result"]["evidence"]
        weak = deepcopy(row)
        weak["binding"]["strict"] = False
        with self.assertRaisesRegex(ValueError, "严格"):
            review(weak)
        row["claims"]["film"].update(f=1, evidence=["C"])
        with self.assertRaisesRegex(ValueError, "另一承诺"):
            review(row)

    def test_reject_unreviewed_asset(self):
        row = absence()
        r = row["record"]
        source = r["sources"]["C"]
        source.update(origin="visual", observation=dict(asset="a", key="x"))
        r["materials"] = {
            "a": dict(
                stage="content",
                kind="image",
                status="ready",
                coverage="partial",
                warnings=[],
                note="只看了局部",
                locations={"x": source["at"]},
                sha256="a" * 64,
            )
        }
        with self.assertRaisesRegex(ValueError, "局部采样"):
            run(row)


def hierarchy():
    return json.loads((SKILL / "references/hierarchy.json").read_text())


class Hierarchy(unittest.TestCase):
    def test_same_denominator_and_no_leak(self):
        x = hierarchy()
        plan = x["plan"]
        self.assertEqual(set(run(dict(plan=plan))["claims"]), {"export"})
        self.assertEqual(run(x), call_tool("clickbait_annotate", x))
        with self.assertRaises(ValueError):
            run(dict(plan=plan, findings=x["findings"]))
        before = review(x["record"])
        for state in ("conflict", "met", "unknown"):
            x["findings"]["users"].update(state=state, refs=["D"])
            self.assertEqual(run(x)["result"], before)

    def test_validate_details(self):
        for key, val in [
            ("parent", None),
            ("parent", "missing"),
            ("role", "atom"),
            ("cue", "未提及时长"),
            ("display", ["D"]),
            ("test", ""),
            ("state", "met"),
        ]:
            with self.subTest(key=key, val=val), self.assertRaises(ValueError):
                p = hierarchy()["plan"]
                p["details"]["offline"][key] = val
                run(dict(plan=p))
        p = hierarchy()["plan"]
        p["details"]["copy"] = dict(p["details"]["offline"])
        with self.assertRaises(ValueError):
            run(dict(plan=p))

    def test_validate_findings(self):
        for delta in (
            dict(state="missing"),
            dict(reason=" "),
            dict(refs=[]),
            dict(refs=["T"]),
            dict(refs=["missing"]),
            dict(score=0),
            dict(state="conflict"),
            dict(state="unknown", refs=[]),
        ):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                x = hierarchy()
                x["findings"]["offline"].update(delta)
                run(x)
        for extra in (True, False):
            x = hierarchy()
            if extra:
                x["findings"]["more"] = x["findings"]["users"]
            else:
                del x["findings"]["users"]
            with self.assertRaises(ValueError):
                run(x)

    def test_report_misaligned_ids(self):
        x = hierarchy()
        x["findings"]["other"] = x["findings"].pop("users")
        with self.assertRaisesRegex(ValueError, "findings .*缺少 users，多出 other"):
            run(dict(x, view="summary", inherit=True))
        x = example()
        del x["routes"]["extra"]
        with self.assertRaisesRegex(ValueError, "缺少 extra"):
            run(x)

    def test_fully_counted_and_sibling(self):
        from annotation import check_findings

        x = hierarchy()
        p, r, f = x["plan"], x["record"], x["findings"]
        c = r["claims"]["export"]
        c["count"] = dict(valid=3, total=3, unknown=0)
        f["offline"]["state"] = "conflict"
        with self.assertRaisesRegex(ValueError, "完全兑现"):
            check_findings(p, r, f)
        c["count"]["valid"] = 2
        check_findings(p, r, f)
        c["path"] = "demo"
        f["offline"]["refs"] = ["E"]
        with self.assertRaisesRegex(ValueError, "跨路径"):
            check_findings(p, r, f)

    def test_specialized_pairs(self):
        import csv

        from annotation import KINDS
        from induction import ANCHORS

        with (SKILL.parents[1] / "evaluation/boundaries57.tsv").open() as f:
            rows = list(csv.DictReader(f, delimiter="\t"))
        self.assertEqual(len(set(r["id"] for r in rows)), 19)
        for code in ("IM01", "IM03"):
            self.assertEqual({r[code] for r in rows}, set(ANCHORS[code]) | {"-"})
            self.assertEqual(
                [ANCHORS[code][v] for v in dict.fromkeys(r[code] for r in rows if r[code] != "-")],
                [1, 2, 3, 4],
            )
        for r in rows:
            self.assertTrue(set(r["独立承诺"].split(",")) <= set(KINDS))
            for key in ("支撑事实", "附属条件"):
                for cue in r[key].split(","):
                    if cue != "-":
                        self.assertIn(cue, r["展示"])
        self.assertEqual(rows[4]["展示"], rows[5]["展示"])
        self.assertNotEqual(rows[4]["IM01"], rows[5]["IM01"])
        row = next(r for r in rows if r["id"] == "H7")
        p = dict(
            id="H7",
            entry="已决赛果查询卡",
            neutral="查询本场总决赛冠军",
            display={"T": row["展示"]},
            paths={"main": {"end": "read", "goal": "赛果"}},
            atoms={
                "winner": dict(
                    kind="answer",
                    cue="冠军",
                    test="给出获胜者",
                    text="公布冠军",
                    importance=3,
                    path="main",
                    display=["T"],
                    basis="strong_implicit",
                    why=row["可核条件或反证"],
                )
            },
        )
        self.assertEqual(run(dict(plan=p))["claims"]["winner"]["basis"], "strong_implicit")
        del p["atoms"]["winner"]["why"]
        with self.assertRaises(ValueError):
            run(dict(plan=p))
