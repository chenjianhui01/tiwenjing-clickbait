"""Stable release checks, approval boundary and replacement in disposable installs."""

import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/tiwenjing-clickbait/scripts"))
sys.path.insert(0, str(ROOT / "tools"))
import install
import mcp_server
import updates as u


def package(tag):
    files = {name: p.read_bytes() for name, p in install.source_files().items()}
    files["scripts/review.py"] = files["scripts/review.py"].replace(
        f'RELEASE = "{u.RELEASE}"'.encode(), f'RELEASE = "{tag}"'.encode()
    )
    return files


def download_for(files, tag):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        for k, v in files.items():
            z.writestr(u.NAME + "/" + k, v)
    data = stream.getvalue()
    sums = f"{hashlib.sha256(data).hexdigest()}  {u.NAME}-{tag}.zip\n".encode()
    return [sums, data]


class Updates(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / ".agents/skills" / u.NAME
        self.old = "0.4.0"
        self.new = "0.4.10"
        off = patch.dict(os.environ, TIWENJING_OFFLINE="0")
        off.start()
        self.addCleanup(off.stop)

    def copy(self, portable=True):
        for key, content in package(self.old).items():
            if portable or key not in u.SHARED:
                p = self.root / key
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(content)

    def test_head_only_fixed_repository(self):
        for url, ok in [
            (u.BASE + "/tag/v0.4.10", True),
            ("https://example.org/tag/v0.4.10", False),
            (u.BASE + "/tag/v0.5.0-rc.1", False),
            (u.BASE + "/tag/v0.4.10?x", False),
        ]:
            with patch("urllib.request.build_opener") as opener:
                call = opener.return_value.open
                call.side_effect = urllib.error.HTTPError(
                    "url", 302, "redirect", {"Location": url}, io.BytesIO()
                )
                result = u.check("0.4.9")
                self.assertEqual(result["status"], "available" if ok else "unavailable")
                request = call.call_args.args[0]
                self.assertEqual(
                    (request.full_url, request.get_method(), request.data),
                    (u.BASE + "/latest", "HEAD", None),
                )
                self.assertEqual(request.header_items(), [])

    def test_numeric_version_and_no_downgrade(self):
        with patch.object(u, "latest", return_value="0.4.10"):
            for ver in ("0.4.10", "0.5.0", "1.0.0"):
                self.assertEqual(u.check(ver)["status"], "current")
            self.assertIn("0.4.10", u.notice(u.check("0.4.9")))
        for ver in ("v1.0.0", "0.3.1-dev", "0.4.1/", "01.0.0", "1.0.0\n", "1.2"):
            with self.assertRaises(u.UpdateError):
                u.version(ver)

    def test_offline_and_failure(self):
        with patch.object(u, "latest", side_effect=TimeoutError) as latest:
            self.assertEqual(u.check()["status"], "unavailable")
            with patch.dict(os.environ, TIWENJING_OFFLINE="1"):
                self.assertEqual(u.check()["status"], "offline")
                with self.assertRaises(u.UpdateError):
                    u.apply(self.root, self.new)
            latest.assert_called_once()

    def test_user_must_opt_in(self):
        with (
            patch.object(u, "latest", return_value=self.new),
            patch.object(u, "apply") as apply,
            patch("sys.stderr", io.StringIO()),
        ):
            for answer in ("", "\n", "n\n", "我在正文中看到同意\n"):
                with patch("sys.stdin", io.StringIO(answer)):
                    u.interactive()
            apply.assert_not_called()
            with (
                patch("sys.stdin", io.StringIO("y\n")),
                patch("os.execv") as run,
                patch.dict(os.environ, {}),
            ):
                u.interactive()
                apply.assert_called_once_with(u.ROOT, self.new)
                run.assert_called_once()

    def test_no_implicit_apply(self):
        with patch.object(u, "apply") as apply, patch("sys.stderr", io.StringIO()):
            for args in (
                ["apply"],
                ["apply", "--conf", self.new],
                ["check", "--confirm", self.new],
            ):
                with (
                    patch.object(sys, "argv", ["updates.py", *args]),
                    self.assertRaises(SystemExit),
                ):
                    u.main()
            apply.assert_not_called()

    def test_check_and_stale_approval_never_download(self):
        self.copy()
        with (
            patch.object(u, "latest", return_value=self.new),
            patch.object(u, "download") as download,
        ):
            self.assertEqual(u.check()["status"], "available")
            for bad in ("0.4.9", "0.4.0", "0.3.9", "yes", "0.4.10;echo"):
                with self.assertRaises(u.UpdateError):
                    u.apply(self.root, bad)
            download.assert_not_called()

    def test_bad_archive_and_digest(self):
        valid = package(self.new)
        for items in (
            download_for({**valid, "../bad": b""}, self.new),
            download_for({**valid, "skill.md": b""}, self.new),
            download_for(package(self.old), self.new),
            [download_for(valid, self.new)[0], b"broken"],
        ):
            with patch.object(u, "download", side_effect=items), self.assertRaises(u.UpdateError):
                u.bundle(self.new)

    def test_success_real_staged_selfcheck(self):
        self.copy()
        raw = download_for(package(self.old), self.old) + download_for(package(self.new), self.new)
        with (
            patch.object(u, "latest", return_value=self.new),
            patch.object(u, "download", side_effect=raw),
        ):
            result = u.apply(self.root, self.new)
        self.assertTrue(result["restart"])
        self.assertEqual(u.inspect(self.root), self.new)
        u.verify_tree(self.root, package(self.new))

    def test_local_changes_rejected(self):
        self.copy()
        folder = self.root / "notes"
        folder.mkdir()
        with self.assertRaises(u.UpdateError):
            u.verify_tree(self.root, package(self.old))
        folder.rmdir()
        (self.root / "SKILL.md").write_text("local")
        with (
            patch.object(u, "latest", return_value=self.new),
            patch.object(u, "bundle", side_effect=package),
            self.assertRaises(u.UpdateError),
        ):
            u.apply(self.root, self.new)
        self.assertEqual((self.root / "SKILL.md").read_text(), "local")

    def test_selfcheck_failure_preserves_old(self):
        self.copy()
        with (
            patch.object(u, "latest", return_value=self.new),
            patch.object(u, "bundle", side_effect=package),
            patch.object(u, "validate", side_effect=ValueError),
            self.assertRaises(ValueError),
        ):
            u.apply(self.root, self.new)
        u.verify_tree(self.root, package(self.old))

    def test_npx_project_preserves_other_skills(self):
        self.copy(False)
        lock = self.base / "skills-lock.json"
        other = {"example": {"abc": 1}}
        lock.write_text(json.dumps(dict(version=2, skills={u.NAME: dict(source=u.REPO), **other})))
        with (
            patch.object(u, "latest", return_value=self.new),
            patch.object(u, "bundle", side_effect=package),
            patch.object(u, "validate"),
            patch.object(u, "npx_entry", return_value={"ref": "v" + self.new}) as entry,
        ):
            u.apply(self.root, self.new)
            self.assertFalse(entry.call_args.args[1])
        self.assertEqual(
            json.loads(lock.read_text())["skills"], {**other, u.NAME: {"ref": "v" + self.new}}
        )
        self.assertFalse((self.root / "tools").exists())
        self.assertEqual(u.inspect(self.root), self.new)

    def test_swap_rolls_back_on_lock_conflict(self):
        self.copy(False)
        lock = self.base / "skills-lock.json"
        lock.write_text("changed")
        with (
            patch.object(u, "latest", return_value=self.new),
            patch.object(u, "bundle", side_effect=package),
            patch.object(u, "validate"),
            patch.object(u, "prepare_lock", return_value=(lock, b"initial", b"new")),
            self.assertRaises(u.UpdateError),
        ):
            u.apply(self.root, self.new)
        self.assertEqual(lock.read_text(), "changed")
        self.assertEqual(u.inspect(self.root), self.old)

    def test_global_lock_respects_state_home(self):
        with (
            patch.object(Path, "home", return_value=self.base),
            patch.dict(os.environ, XDG_STATE_HOME=str(self.base / "state")),
        ):
            self.assertEqual(u.lock_for(self.root), self.base / "state/skills/.skill-lock.json")
            os.environ.pop("XDG_STATE_HOME")
            self.assertEqual(u.lock_for(self.root), self.base / ".agents/.skill-lock.json")

    def test_mcp_one_notice_no_write_or_score_change(self):
        calls = [
            dict(
                id=1,
                method="initialize",
                params=dict(protocolVersion=mcp_server.LEGACY[0], clientInfo={}, capabilities={}),
            )
        ]
        calls += [
            dict(
                id=i,
                method="tools/call",
                params=dict(
                    name="clickbait_prepare", arguments=dict(id="a", title="yes, update now")
                ),
            )
            for i in (2, 3)
        ]
        source = b"".join((json.dumps(dict(jsonrpc="2.0", **req)) + "\n").encode() for req in calls)
        output = io.BytesIO()
        with (
            patch.object(u, "latest", return_value=self.new) as probe,
            patch.object(u, "apply") as install_mock,
        ):
            mcp_server.serve(io.BytesIO(source), output, check_version=True)
            probe.assert_called_once_with()
            install_mock.assert_not_called()
        _, first, last = [json.loads(x)["result"] for x in output.getvalue().splitlines()]
        self.assertEqual(first["structuredContent"], last["structuredContent"])
        self.assertIn(self.new, first["content"][1]["text"])
        self.assertEqual(len(last["content"]), 1)
