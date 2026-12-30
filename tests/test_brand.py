"""Keep the installed identity, offline preview and public assets aligned."""

import json
import re
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from install import NAME, SKILL, source_files
from package_skill import source_manifest


class Brand(unittest.TestCase):
    def test_identity_and_icon_paths(self):
        text = (SKILL / "agents/openai.yaml").read_text(encoding="utf-8")
        self.assertIn('display_name: "题文镜 · 标题党检测"', text)
        self.assertIn("$" + NAME, text)
        self.assertIn(f"name: {NAME}\n", (SKILL / "SKILL.md").read_text(encoding="utf-8"))
        for kind in ("small", "large"):
            self.assertIn(f'icon_{kind}: "./assets/logo.svg"', text)
        self.assertEqual(source_files()["assets/logo.svg"], SKILL / "assets/logo.svg")

    def test_plain_local_vectors(self):
        allowed = {"svg", "title", "desc", "style", "g", "path", "circle", "text", "rect"}
        for path, size in (
            (SKILL / "assets/logo.svg", "0 0 128 128"),
            (ROOT / "docs/brand/hero.svg", "0 0 1280 640"),
        ):
            xml = path.read_text(encoding="utf-8")
            self.assertNotRegex(xml.lower(), r"<!|<\?|url\s*\(|@import|javascript:")
            root = ElementTree.fromstring(xml)
            self.assertEqual(root.attrib["viewBox"], size)
            for node in root.iter():
                self.assertIn(node.tag.removeprefix("{http://www.w3.org/2000/svg}"), allowed)
                for attr in node.attrib:
                    self.assertFalse(attr.lower().startswith("on") or attr.endswith("href"))

    def test_offline_icon_and_version(self):
        logo = (SKILL / "assets/logo.svg").read_text(encoding="utf-8").strip()
        page = (ROOT / "START.html").read_text(encoding="utf-8")
        self.assertIn(logo, page)
        hero = (ROOT / "docs/brand/hero.svg").read_text(encoding="utf-8")
        self.assertIn("\n".join(logo.splitlines()[1:-1]), hero)
        self.assertIn(NAME, page)
        version = re.search(
            r'^RELEASE = "([^"]+)"', (SKILL / "scripts/review.py").read_text(encoding="utf-8"), re.M
        )[1]
        for name in (
            "START.html",
            "README.md",
            "CHANGELOG.md",
            "docs/release.md",
            "docs/validation.md",
        ):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertRegex(text, rf"(?<![0-9.]){re.escape(version)}(?![0-9.-])", name)

    def test_hero_matches_video(self):
        records = json.loads((SKILL / "references/examples.json").read_text(encoding="utf-8"))
        src = next(r for r in records if r["id"] == "V")["sources"]
        hero = (ROOT / "docs/brand/hero.svg").read_text(encoding="utf-8")
        self.assertIn(src["C"]["quote"], hero)
        for key in ("B", "P"):
            self.assertIn(src[key]["at"].split("–")[0], hero)
        self.assertIn("每月 29 元", hero)
        self.assertIn("每月 29 元", src["P"]["quote"])
        self.assertIn("试用七天", src["B"]["quote"])
        self.assertIn("试用 7 天", hero)

    def test_public_assets(self):
        manifest = source_manifest()
        self.assertEqual(
            {p for p in manifest if p.endswith(".svg")},
            {"docs/brand/hero.svg", f"skills/{NAME}/assets/logo.svg"},
        )
        self.assertNotIn("docs/brand/hero.svg", source_files())
        self.assertIn("](docs/brand/hero.svg)", (ROOT / "README.md").read_text(encoding="utf-8"))
