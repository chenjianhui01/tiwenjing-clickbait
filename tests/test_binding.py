import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/tiwenjing-clickbait"
sys.path.insert(0, str(SKILL / "scripts"))
from detector import dispatch
from mcp_server import call_tool
from review import review

EXAMPLES = json.loads((SKILL / "references/examples.json").read_text(encoding="utf8"))


def bound_case():
    row = copy.deepcopy(next(x for x in EXAMPLES if x["id"] == "A"))
    row.update(
        version="0.4",
        binding={"work": "A", "entry": "原作", "path": "main"},
        paths={
            "main": {"label": "主入口", "scope": "标题和正文"},
            "body": {"label": "正文路径", "scope": "正文交付", "parent": "main"},
            "other": {"label": "其他路径", "scope": "独立入口"},
        },
    )
    row["sources"]["T"].update(origin="page", observed_at="2026-02-02T09:00:00+08:00", path="main")
    row["sources"]["B"].update(origin="page", observed_at="2026-02-02T09:01:00+08:00", path="body")
    row["readings"][0]["path"] = "main"
    row["claims"]["cost"]["path"] = "main"
    return row


class Binding(unittest.TestCase):
    def test_valid_parent_uses_child_evidence(self):
        result = review(bound_case())
        self.assertEqual(result["binding"]["path"], "main")
        self.assertEqual(result["paths"]["body"]["parent"], "main")
        self.assertFalse(result["clickbait"])

    def test_cli_and_mcp_return_binding(self):
        row = bound_case()
        cli = dispatch("review", row)
        mcp = call_tool("clickbait_review", {"record": row})
        self.assertEqual(cli, mcp)
        self.assertEqual(cli["binding"]["path"], "main")
        self.assertEqual(cli["paths"]["body"]["parent"], "main")

    def test_claim_and_reading_cannot_borrow_sibling_path(self):
        row = bound_case()
        row["claims"]["cost"]["path"] = "other"
        with self.assertRaisesRegex(ValueError, "跨路径"):
            review(row)
        row = bound_case()
        row["readings"][0]["path"] = "other"
        row["readings"][0]["signals"] = {
            "IM01": {"anchor": "omit_detail", "refs": ["T"], "reason": "标题省略细节"}
        }
        with self.assertRaisesRegex(ValueError, "跨路径"):
            review(row)

    def test_d6_and_issue_are_path_scoped(self):
        row = bound_case()
        row["consumption"] = {
            "level": 0,
            "refs": ["B"],
            "reason": "正文直接交付",
            "path": "main",
        }
        self.assertEqual(review(row)["D6"]["path"], "main")
        row["consumption"]["path"] = "other"
        with self.assertRaisesRegex(ValueError, "跨路径"):
            review(row)
        row = bound_case()
        row["sources"]["C"] = {
            "stage": "content",
            "at": "另一入口",
            "quote": "另一路径的反证",
            "origin": "page",
            "observed_at": "2026-02-02T09:02:00+08:00",
            "path": "other",
        }
        row["issues"]["bad"] = {
            "claims": ["cost"],
            "refs": ["C"],
            "kind": "conflict",
            "deviation": 1,
            "impact": {"J1": 1},
            "reason": "跨路径反证",
            "correction": "应使用同路径证据",
        }
        with self.assertRaisesRegex(ValueError, "跨路径"):
            review(row)

    def test_source_metadata_and_correction_clock(self):
        row = bound_case()
        del row["sources"]["T"]["origin"]
        with self.assertRaises(ValueError):
            review(row)
        row = bound_case()
        row["sources"]["T"]["observed_at"] = "2026-02-02T09:00:00"
        with self.assertRaisesRegex(ValueError, "时区"):
            review(row)
        row = bound_case()
        row["sources"]["T"]["correction"] = {"at": None, "reachable": True}
        self.assertEqual(review(row)["evidence"]["sources"]["T"]["correction"]["reachable"], True)
        row["sources"]["T"]["correction"]["at"] = "bad"
        with self.assertRaisesRegex(ValueError, "ISO"):
            review(row)

    def test_observation_cannot_follow_verification_time(self):
        row = bound_case()
        row["verification"] = {
            "published": None,
            "as_of": "2026-02-02T10:00:00+08:00",
            "origins": {},
            "checks": {
                "cost": {
                    "internal": "A",
                    "obligation": "E2",
                    "reason": "正文直接支持",
                    "links": {},
                }
            },
        }
        self.assertIsNotNone(review(row)["verification"])
        row["sources"]["B"]["observed_at"] = "2026-02-02T11:00:00+08:00"
        with self.assertRaisesRegex(ValueError, "晚于核查时点"):
            review(row)

    def test_path_cycles_and_missing_binding_are_rejected(self):
        row = bound_case()
        row["paths"]["main"]["parent"] = "body"
        with self.assertRaisesRegex(ValueError, "循环"):
            review(row)
        row = bound_case()
        del row["binding"]
        with self.assertRaises(ValueError):
            review(row)

    def test_legacy_versions_remain_unchanged(self):
        for row in EXAMPLES:
            self.assertIn(review(row)["version"], ("0.2", "0.3"))


if __name__ == "__main__":
    unittest.main()
