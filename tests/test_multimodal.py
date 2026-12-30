"""Offline protocol, provenance, independent paths and subtitle regressions."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/tiwenjing-clickbait"
sys.path.insert(0, str(SKILL / "scripts"))
from captions import caption_report
from collect import collect
from detector import brief, dispatch
from mcp_server import call_tool
from review import review

SAMPLE = json.loads((SKILL / "references/binding.json").read_text())
VTT = "WEBVTT\n\nNOTE n\n\n00:00.000 --> 00:02.000\n\nid\n00:01.000 --> 00:03.000\n字\n\n00:03.000 --> 00:04.000 line:90%"


class AV(unittest.TestCase):
    def setUp(self):
        self.row = deepcopy(SAMPLE)
        self.src = self.row["sources"]

    def test_channels_and_brief(self):
        result = review(self.row)
        self.assertEqual(call_tool("clickbait_review", {"record": self.row}), result)
        self.assertEqual(result["av_checks"]["label"]["overlap_ms"], [6000, 8000])
        self.assertIsNone(result["D6"])
        self.assertEqual(set(result["D6_by_path"]), {"demo", "extra"})
        with redirect_stdout(io.StringIO()) as out:
            brief(result)
        for word in ("有可达更正", "D6 demo 0", "D6 extra 4"):
            self.assertIn(word, out.getvalue())

    def test_core_dependent_conflict(self):
        self.row["av_checks"]["label"]["depends_on"] = "export"
        with self.assertRaisesRegex(ValueError, "未引用"):
            review(self.row)
        claim = self.row["claims"]["export"]
        claim["evidence"] += ["A", "V"]
        self.assertTrue(review(self.row)["complete"])
        self.src["A"]["correction"]["reachable"] = False
        claim["evidence"].remove("A")
        with self.assertRaisesRegex(ValueError, "保留未知"):
            review(self.row)
        claim["f"] = None
        self.row["scope"]["pending"].append(dict(axis="M", state="missing", reason="更正不可达"))
        self.assertIsNone(review(self.row)["CBI"])

    def test_downgrade_and_empty_reading_path(self):
        self.row["binding"].pop("strict")
        with self.assertRaisesRegex(ValueError, "strict"):
            review(self.row)
        self.row = deepcopy(SAMPLE)
        self.row["paths"]["outside"] = {"label": "其他入口", "scope": "非当前入口"}
        self.row["readings"][0]["path"] = "outside"
        with self.assertRaisesRegex(ValueError, "跨路径"):
            review(self.row)

    def test_identity(self):
        for key in ("work", "entry"):
            for val in (None, "elsewhere"):
                row = deepcopy(SAMPLE)
                row["sources"]["V"][key] = val
                with self.assertRaisesRegex(ValueError, key):
                    review(row)

    def test_subtree(self):
        self.row["binding"]["path"] = "demo"
        with self.assertRaisesRegex(ValueError, "跨路径"):
            review(self.row)

    def test_unreachable_cannot_prove_delivery(self):
        self.src["A"]["correction"]["reachable"] = False
        result = review(self.row)
        self.assertEqual(result["av_checks"]["label"]["state"], "unreachable")
        self.row["claims"]["export"]["evidence"].append("A")
        with self.assertRaisesRegex(ValueError, "不可达"):
            review(self.row)

    def test_ineligible_pair(self):
        for change in (
            {"path": "extra"},
            {"origin": "caption"},
            {"origin": "author"},
            {"origin": "case_file"},
        ):
            row = deepcopy(SAMPLE)
            row["sources"]["A"].update(change)
            with self.assertRaises(ValueError):
                review(row)

    def test_clocks(self):
        for change in (
            {"media": "different"},
            {"start_ms": 0},
            {"end_ms": 700},
            {"start_ms": 9000, "end_ms": 9100},
            {"start_ms": True},
        ):
            row = deepcopy(SAMPLE)
            row["sources"]["A"]["window"].update(change)
            with self.assertRaises(ValueError):
                review(row)
        self.src["A"]["correction"]["at"] = "2026-01-01T09:01:00+08:00"
        with self.assertRaisesRegex(ValueError, "晚于观察"):
            review(self.row)

    def test_later_fix_and_target(self):
        self.src["C"] = deepcopy(self.src["A"])
        self.src["C"]["window"].update(start_ms=13000, end_ms=15000)
        del self.src["A"]["correction"]
        check = self.row["av_checks"]["label"]
        check.update(correction="C", target="A")
        self.assertEqual(review(self.row)["av_checks"]["label"]["state"], "reachable")
        check["target"] = "D"
        with self.assertRaises(ValueError):
            review(self.row)

    def test_av_missing_resolution_and_alignment(self):
        del self.src["A"]["correction"]
        check = self.row["av_checks"]["label"]
        with self.assertRaises(ValueError):
            review(self.row)
        del check["correction"], check["target"]
        self.assertEqual(review(self.row)["av_checks"]["label"]["state"], "unresolved")
        check["relation"] = "aligned"
        self.src["V"]["origin"] = "caption"
        self.assertEqual(review(self.row)["av_checks"]["label"]["state"], "aligned")

    def test_consumer_path_validation(self):
        for path, refs in (("demo", ["E"]), ("extra", ["E"]), ("demo", ["T"])):
            row = deepcopy(SAMPLE)
            row["consumption"] = dict(path=path, refs=refs, level=3, reason="说明")
            with self.assertRaises(ValueError):
                review(row)
        self.row["path_consumption"][0]["refs"] = ["E"]
        with self.assertRaisesRegex(ValueError, "跨路径"):
            review(self.row)

    def test_diagnostic_isolation(self):
        old = review(self.row)
        del self.row["av_checks"], self.row["path_consumption"]
        other = review(self.row)
        for field in ("I", "M", "CBI", "CBI_bounds", "pending", "status", "category", "clickbait"):
            self.assertEqual(old[field], other[field])

    def test_material_origin(self):
        self.src["A"]["observation"] = {"asset": "sub", "key": "cue1"}
        self.row["materials"] = {
            "sub": dict(
                kind="captions",
                stage="content",
                coverage="reviewed",
                status="ready",
                warnings=[],
                note="已查",
                locations={"cue1": self.src["A"]["at"]},
                sha256="0" * 64,
            )
        }
        with self.assertRaisesRegex(ValueError, "其他模态"):
            review(self.row)

    def test_alternative_readings_are_not_path_comparisons(self):
        self.row["readings"] = [dict(path=p, signals={}) for p in ("demo", "extra")]
        self.row["scope"]["pending"].append(dict(axis="I", state="disputed", reason="不同读法"))
        with self.assertRaisesRegex(ValueError, "诱导解释"):
            review(self.row)

    def test_verification_scope(self):
        pair = json.loads((SKILL / "references/timeline.json").read_text())
        for row in pair.values():
            row.update(
                version="0.4",
                binding=dict(work="plan", entry=row["entry"], path="lesson"),
                paths=SAMPLE["paths"],
            )
            for source in row["sources"].values():
                source.update(origin="page", path="demo", observed_at=row["verification"]["as_of"])
            row["readings"][0]["path"] = "demo"
            row["claims"]["p"]["path"] = "demo"
        dispatch("compare", pair)
        for k in ["X", "Y"]:
            row = deepcopy(pair["after"])
            row["sources"][k]["path"] = "extra"
            with self.assertRaisesRegex(ValueError, "跨路径"):
                review(row)
        pair["after"]["binding"]["work"] = "another"
        with self.assertRaisesRegex(ValueError, "同一作品"):
            dispatch("compare", pair)


class Subtitle(unittest.TestCase):
    def test_strict_and_compatible(self):
        with self.assertRaises(ValueError):
            dispatch("captions", dict(text=VTT))
        args = dict(text=VTT.replace("\n", "\r\n"), allow_empty_vtt=True)
        r = dispatch("captions", args)
        self.assertEqual(call_tool("clickbait_captions", args), r)
        self.assertEqual([c["index"] for c in r["cues"]], [2])
        self.assertEqual([c["index"] for c in r["empty"]], [1, 3])
        self.assertTrue(r["check_tail"])
        self.assertEqual(r["timed"], 3)

    def test_invalid_cues(self):
        for text in (
            "WEBVTT\n\n00:00.000 --> 00:02.000",
            VTT.replace("00:02.", "00:00."),
            VTT.replace("00:02.", "00:02,"),
            VTT.replace("WEBVTT", "1"),
            VTT.replace("line:90%", "broken"),
            VTT.replace("字", "<b></b>"),
            VTT.replace("WEBVTT", "WEBVTT\nX-TIMESTAMP-MAP=0"),
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                caption_report(text, True)
        with self.assertRaises(ValueError):
            caption_report(VTT, 1)
        with patch("captions.MAX_CUES", 2), self.assertRaisesRegex(ValueError, "过多"):
            caption_report(VTT, True)

    def test_collect_no_fake_evidence(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as temp:
            base = Path(temp)
            (base / "file.vtt").write_text(VTT)
            manifest = dict(
                id="s",
                title="标题",
                entry="原作",
                assets=[
                    dict(
                        id="sub",
                        kind="captions",
                        stage="content",
                        path="file.vtt",
                        allow_empty_vtt=True,
                    )
                ],
            )
            status = collect(manifest, base, base / "out")
            self.assertEqual(status["sub"]["status"], "partial")
            idx = json.loads((base / "out/index.json").read_text())["sub"]
            self.assertEqual(set(idx["observations"]), {"cue2"})
            self.assertTrue(idx["check_tail"])
            draft = json.loads((base / "out/draft.json").read_text())
            self.assertEqual(set(draft["materials"]["sub"]["locations"]), {"cue2"})
