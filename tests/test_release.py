"""Release gates for the public, source-only and portable packages."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "evaluation"))
from install import NAME, check, install, source_files
from package_skill import (
    archive,
    check_research_fields,
    payload,
    release_directory,
    source_manifest,
)
from replay import replay


class Release(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        work = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)

    def test_portable_install_without_overwrite(self):
        location = self.work / "带 空格"
        path = install(location)
        self.assertEqual(path, location / NAME)
        self.assertEqual(check(path)["tools"], 7)
        with self.assertRaises(FileExistsError):
            install(location)
        (path / "extra.py").write_text("ignored", encoding="ascii")
        with self.assertRaisesRegex(ValueError, "多出文件"):
            check(path)

    def test_incomplete_copy_is_not_launched(self):
        folder = install(self.work)
        (folder / "scripts/mcp_server.py").write_text("raise RuntimeError()", encoding="ascii")
        with self.assertRaisesRegex(ValueError, "文件与源版本"):
            check(folder)

    def test_static_release_manifest(self):
        files = source_manifest()
        self.assertEqual(len([k for k in files if k.startswith("docs/specification/")]), 16)
        self.assertEqual({k for k in files if k.startswith("research/")}, {"research/cases.json"})
        self.assertFalse(any(k.startswith(("tmp/", "dist/", "evaluation/field/")) for k in files))
        self.assertFalse(any(k.startswith("evaluation/") for k in source_files()))
        self.assertTrue(
            all(
                p.suffix
                in (
                    ".md",
                    ".html",
                    ".svg",
                    ".py",
                    ".toml",
                    ".yaml",
                    ".tsv",
                    ".json",
                    ".jsonl",
                    ".srt",
                    ".vtt",
                    "",
                )
                for p in files.values()
            )
        )
        payload(files)
        self.assertIn("LICENSE", source_files())

    def test_distribution_rejects_unlisted_and_relabelled_files(self):
        for name, source in [
            ("evaluation/field/answers.jsonl", ROOT / "README.md"),
            ("README.md", ROOT / "CONTRIBUTING.md"),
            ("../README.md", ROOT / "README.md"),
            ("tmp/internal.md", ROOT / "README.md"),
        ]:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "分发清单"):
                payload({name: source})

    def test_private_fields_block_release_without_echoing_data(self):
        check_research_fields("结合标题与画面检验承诺，说明独立研究的思想。")
        for field, separator in [
            ("导师姓名", "："),
            ("论文题目", "%3A"),
            ("学号", "&#58;"),
            (r"\u5b66\u53f7", '":'),
        ]:
            with self.assertRaises(ValueError) as failure:
                check_research_fields(field + separator + "synthetic-private")
            self.assertNotIn("synthetic-private", str(failure.exception))

    def test_distribution_licenses_and_policy(self):
        portable = payload(source_files())
        full = payload(source_manifest())
        self.assertEqual(portable["LICENSE"], full["LICENSE"])
        self.assertIn(b"MIT License", full["LICENSE"])
        self.assertIn(b"Copyright (c) 2026 chenjianhui\n", full["LICENSE"])
        self.assertIn("保留研究思想、隐藏论文身份信息", full["CONTRIBUTING.md"].decode())
        self.assertIn("SECURITY.md", full)
        self.assertIn("docs/acceptance.md", full)
        self.assertNotIn("docs/acceptance.md", portable)
        ignores = full[".gitignore"].decode().splitlines()
        for path in ("tmp/", "dist/", "evaluation/field/"):
            self.assertIn(path, ignores)

    def test_internal_links(self):
        files = source_manifest()
        for name, path in files.items():
            if path.suffix != ".md":
                continue
            text = path.read_text(encoding="utf8")
            for link in re.findall(r"\]\(([^)\s]+)\)", text):
                if link.startswith(("https://", "http://", "#", "mailto:")):
                    continue
                target = (path.parent / unquote(link.split("#", 1)[0])).resolve()
                relative = target.relative_to(ROOT).as_posix()
                self.assertIn(relative, files, f"{name} 有未打包的链接 {link}")
                if name.startswith("skills/"):
                    self.assertIn(target, source_files().values(), f"{name} 引用了包外文件 {link}")

    def test_release_directories(self):
        for version in ("0.4.0", "0.4.0-rc.8", "0.5.0-alpha.1", "1.0.0"):
            self.assertEqual(release_directory(version), ROOT / "dist" / version)
        for version in ("", ".", "..", "../0.4.0", "/0.4.0", "0.4.0/.."):
            with self.assertRaises(ValueError):
                release_directory(version)

    def test_reproducible_archive(self):
        body = payload(source_files())
        a, b = self.work / "a.zip", self.work / "b.zip"
        archive(a, NAME, body)
        archive(b, NAME, dict(reversed(list(body.items()))))
        self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_raw_mcp_process_modern(self):
        path = install(self.work)
        meta = {
            "io.modelcontextprotocol/protocolVersion": "2026-07-28",
            "io.modelcontextprotocol/clientCapabilities": {},
        }
        reqs = [
            dict(jsonrpc="2.0", id=i, method=m, params=dict(_meta=meta, **p))
            for i, (m, p) in enumerate(
                [
                    ("server/discover", {}),
                    ("tools/list", {}),
                    ("tools/call", {"name": "clickbait_captions", "arguments": {"text": "bad"}}),
                    (
                        "tools/call",
                        {"name": "clickbait_prepare", "arguments": dict(id="X", title="问题？")},
                    ),
                ]
            )
        ]
        data = "".join(json.dumps(r) + "\n" for r in reqs)
        proc = subprocess.run(
            [sys.executable, "-E", "-B", "-S", str(path / "scripts/mcp_server.py")],
            input=data,
            env=dict(os.environ, TIWENJING_OFFLINE="1"),
            text=True,
            capture_output=True,
            timeout=10,
            check=True,
        )
        self.assertEqual(proc.stderr, "")
        items = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual([item["id"] for item in items], list(range(4)))
        self.assertTrue(all(r["result"]["resultType"] == "complete" for r in items))
        self.assertEqual(len(items[1]["result"]["tools"]), 7)
        self.assertTrue(items[2]["result"]["isError"])
        self.assertEqual(items[3]["result"]["structuredContent"]["sources"]["T"]["quote"], "问题？")

    def test_corpus_and_reports(self):
        records = replay()
        self.assertEqual(records["score-all"]["total"], 240)
        self.assertEqual(records["score-all"]["missing"], [])
        self.assertEqual(records["compare-ab"]["paired"], 24)
