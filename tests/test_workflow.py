import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/tiwenjing-clickbait"
sys.path.insert(0, str(SKILL / "scripts"))
from planning import plan
from review import review
from verification import timeline


def fixture(name):
    return json.loads((SKILL / "references" / (name + ".json")).read_text(encoding="utf8"))


class Planning(unittest.TestCase):
    def setUp(self):
        self.arg = fixture("plan")

    def test_offline(self):
        result = plan(self.arg)
        self.assertEqual((result["desired"], result["actionable"]), ("deep", "standard"))
        self.assertEqual(result["network_limit"], 0)
        self.assertIn("visual_unavailable", result["gaps"])
        self.assertFalse(result["monitor_started"])

    def test_missing_content(self):
        self.arg["available"] = ["display"]
        self.arg["risks"] = ["high_impact"]
        result = plan(self.arg)
        self.assertEqual(result["actionable"], "quick")
        self.assertIn("content", result["needs"])

    def test_silent_video_and_independent_soundtrack(self):
        self.arg.update(available=["display", "video"], video_has_audio=False)
        self.arg["capabilities"]["vision"] = True
        result = plan(self.arg)
        self.assertIn("verify_frames", result["actions"])
        self.assertNotIn("audio_unavailable", result["gaps"])
        self.arg["capabilities"].update(vision=False, audio=True)
        self.assertEqual(plan(self.arg)["actionable"], "quick")
        self.arg["available"].append("audio")
        self.assertIn("verify_audio", plan(self.arg)["actions"])
        self.arg.update(available=["display", "body"])
        with self.assertRaisesRegex(ValueError, "仅用于视频"):
            plan(self.arg)

    def test_upgrades_and_budget(self):
        self.arg["capabilities"]["web"] = True
        self.arg["budget"].update(allow_network=True, external_limit=3)
        result = plan(self.arg)
        self.assertEqual(result["actionable"], "standard")
        self.assertEqual(result["network_limit"], 3)
        self.arg["available"].append("external")
        self.assertEqual(plan(self.arg)["actionable"], "deep")
        self.arg["budget"]["max_mode"] = "standard"
        self.assertEqual(plan(self.arg)["actionable"], "standard")
        self.arg["requested"] = "quick"
        self.assertEqual(plan(self.arg)["actionable"], "quick")

    def test_continuous_never_starts(self):
        self.arg.update(requested="continuous", id="demo", as_of="2026-01-01T00:00:00Z")
        result = plan(self.arg)
        self.assertIn("explicit_consent_required", result["gaps"])
        self.assertIsNone(result["followup"])
        self.arg["consent"] = dict(
            id="demo",
            until="2026-02-01T00:00:00Z",
            interval_hours=12,
            sources=["https://example.org/press"],
            max_checks=4,
            stop="撤销即停止",
        )
        result = plan(self.arg)
        self.assertFalse(result["monitor_started"])
        self.assertEqual(result["followup"]["max_checks"], 4)
        self.arg["as_of"] = "2026-02-01T00:00:00Z"
        with self.assertRaises(ValueError):
            plan(self.arg)
        self.arg["requested"] = "auto"
        with self.assertRaises(ValueError):
            plan(self.arg)

    def test_unknown_input(self):
        for invalid in [
            {"risks": ["social"]},
            {"requested": "normal"},
            {"available": []},
            {"budget": {}},
        ]:
            with self.assertRaises(ValueError):
                plan({**self.arg, **invalid})


class Verification(unittest.TestCase):
    def setUp(self):
        data = fixture("timeline")
        self.row, self.after = data["before"], data["after"]
        self.v = self.row["verification"]
        self.link = self.v["checks"]["p"]["links"]["X"]

    def verify(self):
        return review(self.row)["verification"]

    def internal(self):
        self.row["mode"] = "standard"
        self.row["sources"].pop("X")
        self.v.update(published=None, origins={}, forecasts={})
        self.v["checks"]["p"]["links"] = {}

    def test_internal_review_without_publication_time(self):
        self.internal()
        base = review({k: v for k, v in self.row.items() if k != "verification"})
        result = review(self.row)
        check = result["verification"]["checks"]["p"]
        self.assertEqual((check["external"], check["later"]), ("unverified", "unverified"))
        self.assertEqual(result["verification"]["source_count"], 0)
        for key in ("I", "M", "CBI", "category", "status"):
            self.assertEqual(result[key], base[key])
        with self.assertRaisesRegex(ValueError, "跨时点"):
            timeline(self.row, self.after)
        self.v["checks"]["p"]["links"]["X"] = self.link
        with self.assertRaisesRegex(ValueError, "来源不存在"):
            self.verify()

    def test_unknown_publication_cannot_date_evidence_or_forecasts(self):
        self.v["published"] = None
        with self.assertRaisesRegex(ValueError, "未知发布时间"):
            self.verify()
        forecasts = self.v["forecasts"]
        self.internal()
        self.v["forecasts"] = forecasts
        with self.assertRaisesRegex(ValueError, "未知发布时间"):
            self.verify()
        self.v.pop("forecasts")
        self.v["as_of"] = "2026-02-02T10:00:00"
        with self.assertRaisesRegex(ValueError, "时区"):
            self.verify()

    def test_unknown_publication_still_needs_standard_content(self):
        self.internal()
        self.row["scope"].update(
            content_complete=False, pending=[dict(axis="M", state="missing", reason="内容未核完")]
        )
        self.row["mode"] = "quick"
        with self.assertRaisesRegex(ValueError, "未知发布时间"):
            self.verify()
        self.row["mode"] = "standard"
        self.row["sources"].pop("B")
        with self.assertRaisesRegex(ValueError, "未知发布时间"):
            self.verify()

    def test_timeline(self):
        guide = (SKILL / "references/workflow.md").read_text(encoding="utf8")
        blocks = [json.loads(raw) for raw in re.findall(r"```json(.*?)```", guide, re.S)]
        self.assertEqual(plan(blocks[0])["actionable"], "standard")
        example = {**self.row, "verification": blocks[-1]}
        self.assertEqual(review(example)["verification"]["checks"]["p"]["external"], "support")
        pair = timeline(self.row, self.after)
        self.assertEqual(pair["before"]["clickbait"], pair["after"]["clickbait"])
        self.assertEqual(pair["changed"]["sources"], ["Y"])
        self.assertEqual(pair["before"]["verification"]["forecasts"]["p"]["outcome"], "not_due")
        self.assertEqual(pair["after"]["verification"]["forecasts"]["p"]["outcome"], "missed")
        with self.assertRaises(ValueError):
            timeline(self.after, self.row)
        self.after["entry"] = "截断版"
        with self.assertRaises(ValueError):
            timeline(self.row, self.after)

    def test_reprints_and_conflicts(self):
        for i in range(5):
            key = f"c{i}"
            self.row["sources"][key] = self.row["sources"]["X"]
            self.v["origins"][key] = dict(self.v["origins"]["X"], url="https://example.org/" + key)
            self.v["checks"]["p"]["links"][key] = self.link
        self.assertEqual(self.verify()["identified_roots"], 1)
        self.assertEqual(self.verify()["source_count"], 6)
        self.v["origins"]["c3"]["root"] = "另一组独立证据"
        self.v["checks"]["p"]["links"]["c3"] = dict(self.link, direction="refute")
        self.assertEqual(self.verify()["checks"]["p"]["external"], "disputed")
        self.assertIs(review(self.row)["clickbait"], False)

    def test_origin_quality(self):
        self.v["origins"]["X"]["quality"] = [4, 4, 4, 4, 2, None]
        result = self.verify()
        self.assertEqual(result["quality"]["X"], {"coverage": 90, "score": 91.67})
        self.v["origins"]["X"]["quality"] = [None] * 6
        self.assertIsNone(self.verify()["quality"]["X"]["score"])
        self.v["origins"]["X"]["quality"] = [4, 4, "N/A", 4, 2, None]
        self.assertEqual(self.verify()["quality"]["X"]["coverage"], 88.24)

    def test_source_layers_and_scope(self):
        source = self.v["origins"]["X"]
        source.update(layer="L3", upstream="采访转载")
        result = self.verify()
        self.assertEqual(result["original_groups"], [])
        self.assertEqual(result["checks"]["p"]["external"], "limited")
        self.assertEqual(result["checks"]["p"]["independent_groups"], [])
        source.update(layer="L5")
        with self.assertRaisesRegex(ValueError, "独立"):
            self.verify()
        source.update(layer="L0")
        self.link["quality"][4] = 0
        with self.assertRaisesRegex(ValueError, "充分"):
            self.verify()

    def test_credibility_is_not_classification(self):
        self.link["direction"] = "refute"
        self.assertEqual(self.verify()["checks"]["p"]["support_status"], "U")
        self.v["checks"]["p"]["internal"] = "C"
        self.assertEqual(self.verify()["checks"]["p"]["support_status"], "X")
        self.assertFalse(review(self.row)["clickbait"])
        self.v["forecasts"]["p"]["displayed"] = 4
        self.v["forecasts"]["p"]["original"] = 1
        self.assertEqual(self.verify()["forecasts"]["p"]["amplification"], "severe")
        self.assertFalse(review(self.row)["clickbait"])

    def test_resolution_must_follow_deadline(self):
        v = self.after["verification"]
        v["origins"]["Y"]["published"] = "2026-03-01T11:30:00Z"
        with self.assertRaisesRegex(ValueError, "到期"):
            review(self.after)
        v["forecasts"]["p"]["resolution"]["outcome"] = "met"
        result = review(self.after)
        self.assertEqual(result["verification"]["forecasts"]["p"]["outcome"], "met")
        v["published"] = "2026-02-01T00:00:01Z"
        with self.assertRaisesRegex(ValueError, "发布时间"):
            timeline(self.row, self.after)

    def test_invalid_dates_and_reused_urls(self):
        for when in ("0001-01-01T00:00:00+12:00", "bad"):
            with self.assertRaises(ValueError):
                self.v["as_of"] = when
                self.verify()
        self.after["verification"]["origins"]["Y"]["url"] = "https://example.org/plan#new"
        with self.assertRaisesRegex(ValueError, "独立"):
            review(self.after)

    def test_forecast_timing(self):
        self.v["forecasts"]["p"]["resolution"] = self.after["verification"]["forecasts"]["p"][
            "resolution"
        ]
        with self.assertRaisesRegex(ValueError, "未到期"):
            self.verify()
        self.v["forecasts"].clear()
        later = "2026-02-02T07:00:00+08:00"
        self.v["origins"]["X"].update(published=later, retrieved=later)
        self.link["direction"] = "refute"
        result = self.verify()["checks"]["p"]
        self.assertEqual((result["external"], result["later"]), ("unverified", "refute"))

    def test_disallow_late_support(self):
        self.v["origins"]["X"].update(
            published="2026-02-02T00:00:00Z", retrieved="2026-02-02T01:00:00Z"
        )
        with self.assertRaisesRegex(ValueError, "未来"):
            self.verify()

    def test_untraced_and_scope(self):
        self.link["same_scope"] = False
        self.assertEqual(self.verify()["checks"]["p"]["external"], "limited")
        self.link["same_scope"] = True
        self.v["origins"]["X"]["root"] = None
        self.assertEqual(self.verify()["untraced"], 1)
        self.assertEqual(self.verify()["checks"]["p"]["external"], "limited")

    def test_distortion_needs_original_and_attribution(self):
        self.link["direction"] = "refute"
        self.assertIs(review(self.row)["clickbait"], False)
        self.row["issues"]["quote"] = dict(
            claims=["p"],
            kind="citation",
            refs=["X"],
            deviation=4,
            impact={"J7": 3},
            reason="原声明与标题相反",
            correction="仅计划",
            core_effect="确定性反转",
        )
        with self.assertRaisesRegex(ValueError, "引用"):
            self.verify()
        self.row["issues"]["quote"]["refs"].append("B")
        self.assertIs(review(self.row)["clickbait"], True)
        del self.v["checks"]["p"]["promise"]
        with self.assertRaisesRegex(ValueError, "反证"):
            self.verify()
        self.v["checks"]["p"]["promise"] = "EC05"
        self.link["same_scope"] = False
        with self.assertRaisesRegex(ValueError, "反证"):
            self.verify()

    def test_external_cannot_go_missing(self):
        del self.v["origins"]["X"]
        with self.assertRaises(ValueError):
            self.verify()
        del self.row["verification"]
        with self.assertRaises(ValueError):
            self.verify()

    def test_future_disclosure_is_not_evidence(self):
        self.v["as_of"] = "2026-02-01T08:00:00"
        with self.assertRaisesRegex(ValueError, "时区"):
            self.verify()
