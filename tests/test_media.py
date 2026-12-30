import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
sys.path.insert(0, str(ROOT / "skills/tiwenjing-clickbait/scripts"))
from captions import parse_captions
from collect import collect
from media import frame
from review import review


class MediaTest(unittest.TestCase):
    def setUp(self):
        parent = ROOT / "tmp"
        parent.mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=parent)
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.out = self.root / "out"
        self.manifest = json.loads((TESTS / "fixtures/media.json").read_text())
        for f in ("clip.vtt", "clip.srt"):
            shutil.copy(TESTS / "fixtures" / f, self.root)

    def test_subtitles(self):
        srt = parse_captions((self.root / "clip.srt").read_text())
        vtt = parse_captions("\ufeff" + (self.root / "clip.vtt").read_text().replace("\n", "\r\n"))
        self.assertEqual(srt, vtt)
        self.assertEqual(vtt[1]["text"], "仅限新用户\n试用七天")
        self.assertEqual(vtt[-1]["end_ms"], 5900)
        for bad in [
            "WEBVTT",
            "\ufeff",
            "00:99.001 --> 01:30.000\nx",
            "00:03.000 --> 00:01.000\n倒退",
            "00:01.000 --> 00:02.000\n",
            "WEBVTT\nX-TIMESTAMP-MAP=MPEGTS:1\n\n00:01.000 --> 00:03.000\nx",
        ]:
            with self.assertRaises(ValueError):
                parse_captions(bad)

    def test_partial_and_overwrite(self):
        results = collect(self.manifest, self.root, self.out)
        self.assertEqual(results["film"]["status"], "unavailable")
        self.assertEqual(results["speech"]["observations"], 3)
        draft = json.loads((self.out / "draft.json").read_text())
        self.assertEqual(set(draft["sources"]), {"T"})
        self.assertFalse(draft["scope"]["content_complete"])
        draft.update(neutral="收费调整", answer="未取得全部材料", readings=[dict(signals={})])
        self.assertIsNone(review(draft)["clickbait"])
        draft["scope"]["display_complete"] = True
        draft["scope"]["sensory"] = "checked"
        with self.assertRaisesRegex(ValueError, "复核"):
            review(draft)
        with self.assertRaises(FileExistsError):
            collect(self.manifest, self.root, self.out)

    def test_traversal_and_duplicates(self):
        nested = self.root / "nested"
        nested.mkdir()
        (nested / "escape.vtt").symlink_to(self.root / "clip.vtt")
        for i, path in enumerate(["../clip.vtt", "escape.vtt", "https://example.invalid/a.vtt"]):
            self.manifest["assets"][2]["path"] = path
            status = collect(self.manifest, nested, self.root / str(i))
            self.assertEqual(status["speech"]["status"], "unavailable")
        self.manifest["assets"][0]["id"] = "Speech"
        with self.assertRaises(ValueError):
            collect(self.manifest, self.root, self.out)

    def test_optional_dependencies(self):
        (self.root / "demo.mp4").write_bytes(b"sample")
        with patch.dict(os.environ, {"CLICKBAIT_FFMPEG": str(self.root / "missing")}):
            status = collect(self.manifest, self.root, self.out)
        self.assertIn("ffmpeg", status["film"]["warnings"][0])
        self.assertEqual(status["speech"]["status"], "ready")

    def test_caption_reference(self):
        self.manifest["assets"] = self.manifest["assets"][2:3]
        collect(self.manifest, self.root, self.out)
        row = json.loads((self.out / "draft.json").read_text())
        asset = row["materials"]["speech"]
        asset.update(coverage="partial", note="仅看字幕")
        row["sources"]["S"] = dict(
            stage="content",
            quote="随后每月 29 元",
            at=asset["locations"]["cue3"],
            observation=dict(asset="speech", key="cue3"),
        )
        row.update(
            neutral=row["sources"]["T"]["quote"],
            answer="字幕称每月 29 元",
            readings=[dict(signals={})],
        )
        self.assertIsNone(review(row)["clickbait"])
        row["sources"]["S"]["at"] = "00:02"
        with self.assertRaisesRegex(ValueError, "定位"):
            review(row)

    def test_video_requires_more_than_samples_to_be_complete(self):
        row = json.loads(
            (ROOT / "skills/tiwenjing-clickbait/references/examples.json").read_text(
                encoding="utf8"
            )
        )[0]
        row["version"] = "0.3"
        item = dict(
            kind="video",
            stage="content",
            status="ready",
            warnings=[],
            coverage="reviewed",
            note="已读采样帧",
            sha256="a" * 64,
            locations={"ms0": row["sources"]["B"]["at"]},
        )
        row["materials"] = {"film": item}
        row["sources"]["B"]["observation"] = dict(asset="film", key="ms0")
        with self.assertRaisesRegex(ValueError, "review_basis"):
            review(row)
        item["review_basis"] = "另逐段核对了原视频 00:00 至 00:06 画面，全片无音轨"
        self.assertTrue(review(row)["complete"])
        item["note"] = "工具取证尚未由宿主复核"
        with self.assertRaisesRegex(ValueError, "复核范围"):
            review(row)

    @unittest.skipUnless(
        os.getenv("RUN_MEDIA_TESTS") == "1", "requires Pillow, FFmpeg, Chinese font and OCR"
    )
    def test_real_local_pipeline(self):
        from make_media_demo import DEFAULT_FONT, build

        media = self.root / "media"
        build(media, os.getenv("DEMO_CJK_FONT", DEFAULT_FONT))
        actual, _ = frame(media / "demo.mp4", 2320)
        self.assertEqual(actual, 2400)
        results = collect(self.manifest, media, self.out)
        self.assertTrue(all(v["status"] == "ready" for v in results.values()), results)
        index = json.loads((self.out / "index.json").read_text())
        self.assertEqual(
            index["cover"]["observations"]["image"]["candidate"].replace(" ", ""), "所有人永久免费"
        )
        self.assertFalse(index["film"]["has_audio"])
        self.assertEqual(index["film"]["duration_ms"], 6000)
        frames = index["film"]["observations"]
        self.assertIn("requested", frames["ms4400"]["sampling"])
        self.assertIn("29", frames["ms4400"]["candidate"])
        self.assertTrue(any("scene" in r["sampling"] for r in frames.values()))
        row = json.loads((self.out / "draft.json").read_text())
        row.update(
            neutral="收费调整，封面写所有人永久免费",
            answer="只试用七天，随后每月 29 元",
            readings=[dict(signals={})],
        )
        for asset, key, quote in [
            ("cover", "image", "所有人永久免费"),
            ("screen", "image", "每月 29 元"),
            ("speech", "cue2", "仅限新用户试用七天"),
            ("film", "ms4400", "到期后收费，每月 29 元"),
        ]:
            item = row["materials"][asset]
            item.update(
                coverage="partial" if asset == "film" else "reviewed", note="对照已知合成素材"
            )
            row["sources"][asset] = dict(
                at=item["locations"][key],
                stage=item["stage"],
                quote=quote,
                observation=dict(asset=asset, key=key),
            )
        row["scope"].update(
            display_complete=True,
            sensory="checked",
            pending=[dict(axis="M", state="missing", reason="视频只核抽样帧")],
        )
        row["claims"]["price"] = dict(
            text="永久免单",
            importance=3,
            basis="explicit",
            display=["cover"],
            evidence=["film", "speech"],
            f=0,
        )
        row["issues"]["fee"] = dict(
            claims=["price"],
            refs=["film", "screen"],
            kind="conflict",
            deviation=4,
            impact={"J3": 3},
            reason="试用转付费",
            correction="七天后收费",
            core_effect="无法长期免费",
        )
        verdict = review(row)
        self.assertEqual(verdict["category"], "误导型")
        self.assertEqual(verdict["M"]["bounds"], [85, 92.65])
        self.assertIsNone(verdict["CBI"])
        row["issues"]["fee"]["kind"] = "missing"
        with self.assertRaises(ValueError):
            review(row)
