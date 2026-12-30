"""Rehearse the public entry points using only the standard library and synthetic data."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import install


class Onboarding(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.work = self.root / "示例 项目"
        self.work.mkdir()

    def invoke(self, *args, base=ROOT, status=0):
        run = subprocess.run(
            [sys.executable, *install.RUNTIME_FLAGS, base / "tools/install.py", *args],
            cwd=self.root,
            capture_output=True,
            encoding="utf-8",
            timeout=45,
        )
        self.assertEqual(run.returncode, status, run.stderr)
        return run.stderr if status else run.stdout

    def test_demo_is_read_only_and_portable(self):
        result = self.invoke("--demo")
        self.assertIn("误导型  ·  指数 85", result)
        self.assertIn("分型待核", result)
        self.assertNotIn("指数 None", result)
        self.assertEqual(list(self.work.iterdir()), [])
        copied = install.install(self.root)
        self.assertEqual(result, self.invoke("--demo", base=copied))
        self.assertEqual((copied / "START.html").read_bytes(), (ROOT / "START.html").read_bytes())

    def test_project_and_repeat(self):
        args = ("--project", self.work)
        self.assertIn("已安装并通过自检", self.invoke(*args))
        skill = self.work / ".agents/skills" / install.NAME
        marker = skill / "SKILL.md"
        before = marker.stat().st_mtime_ns
        (skill / ".DS_Store").write_bytes(b"ignored metadata")
        self.assertIn("未覆盖", self.invoke(*args, "--host", "codex"))
        self.assertEqual(marker.stat().st_mtime_ns, before)
        marker.write_bytes(b"edited")
        self.assertIn("不一致", self.invoke(*args, status=2))
        self.assertEqual(marker.read_bytes(), b"edited")

    def test_legacy_skill_is_untouched(self):
        old = self.work / ".agents/skills/clickbait-detector"
        old.mkdir(parents=True)
        marker = old / "SKILL.md"
        marker.write_bytes(b"existing installation")
        report = json.loads(self.invoke("--project", self.work, "--json"))
        self.assertEqual(list(report["mcpServers"]), ["tiwenjing-clickbait"])
        self.assertEqual(Path(report["skill"]), old.parent / "tiwenjing-clickbait")
        self.assertEqual(marker.read_bytes(), b"existing installation")

    def test_other_hosts_and_json(self):
        portable = install.install(self.root)
        for host in ("claude", "gemini"):
            with self.subTest(host=host):
                r = json.loads(
                    self.invoke("--project", self.work, "--host", host, "--json", base=portable)
                )
                folder = self.work / f".{host}" / "skills" / install.NAME
                self.assertEqual(Path(r["skill"]), folder)
                self.assertEqual((r["examples"], r["tools"]), (11, 7))
                self.assertEqual(
                    Path(r["mcpServers"][install.NAME]["args"][-1]),
                    folder / "scripts/mcp_server.py",
                )
                self.assertEqual(
                    install.source_files().keys(),
                    {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()},
                )

    def test_failed_install_can_retry(self):
        path = self.work / ".agents/skills" / install.NAME
        with (
            patch.object(install, "check", side_effect=ValueError("自检失败")),
            self.assertRaisesRegex(ValueError, "自检失败"),
        ):
            install.project(self.work, "codex")
        self.assertFalse(path.exists())
        with (
            patch.object(
                install, "source_files", return_value={"tools/no.py": self.root / "missing"}
            ),
            self.assertRaises(FileNotFoundError),
        ):
            install.project(self.work, "codex")
        self.assertFalse(path.exists())
        self.assertEqual(install.install(path.parent), path)

    def test_explicit_existing_project(self):
        self.assertIn("已有的项目目录", self.invoke("--project", self.root / "missing", status=2))
        self.assertIn("已有的项目目录", self.invoke("--project", Path.home(), status=2))
        self.assertIn("--project", self.invoke("--host", "codex", "--demo", status=2))
        self.assertIn("仅提供", self.invoke("--demo", "--json", status=2))
        self.assertFalse((self.root / "missing").exists())

    def test_no_linked_project_install(self):
        link = self.work / ".agents"
        try:
            link.symlink_to(self.root, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertIn("链接", self.invoke("--project", self.work, status=2))
        self.assertFalse((self.root / "skills").exists())

    def test_offline_examples_match_reviews(self):
        page = (ROOT / "START.html").read_text(encoding="utf-8")
        self.assertIn("default-src 'none'", page)
        rows = json.loads(
            re.search(r'<script id="examples" type="application/json">(.*?)</script>', page, re.S)[
                1
            ]
        )
        self.assertEqual(set(rows), set("ABGPV"))
        fixtures = install.SKILL / "references/examples.json"
        records = {r["id"]: r for r in json.loads(fixtures.read_text(encoding="utf-8"))}
        out = subprocess.check_output(
            [
                sys.executable,
                *install.RUNTIME_FLAGS,
                install.SKILL / "scripts/detector.py",
                "review",
                "--summary",
                fixtures,
            ]
        )
        summary = {r["id"]: r for r in map(json.loads, out.splitlines())}
        for k, card in rows.items():
            with self.subTest(case=k):
                for field in ("I", "M", "label", "CBI"):
                    self.assertEqual(card[field], summary[k][field])
                for name, source in records[k]["sources"].items():
                    field = (
                        "title"
                        if name == "T"
                        else "cover"
                        if source["stage"] == "display"
                        else "content"
                    )
                    self.assertIn(source["quote"].rstrip("。"), card[field])
