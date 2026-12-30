"""Check the official release. Only apply an explicitly approved stable version."""

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from contextlib import contextmanager
from pathlib import Path

from review import RELEASE

NAME = "tiwenjing-clickbait"
REPO = "chenjianhui01/" + NAME
BASE = "https://github.com/" + REPO + "/releases"
ROOT = Path(__file__).absolute().parents[1]
SHARED = {"tools/install.py", "START.html", "LICENSE"}
LIMIT = 8 * 1024 * 1024


class UpdateError(Exception):
    pass


def ensure(condition, message):
    if not condition:
        raise UpdateError(message)


def version(value):
    ensure(
        isinstance(value, str)
        and re.fullmatch(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}", value),
        "只支持正式版本号，如 0.4.1",
    )
    return tuple(map(int, value.split(".")))


class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never follow the version probe. Only GitHub's asset CDN may serve downloads.
        if req.get_method() == "HEAD":
            return None
        ensure(newurl.startswith("https://release-assets.githubusercontent.com/"), "附件地址异常")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def latest():
    request = urllib.request.Request(BASE + "/latest", method="HEAD")
    try:
        with urllib.request.build_opener(Redirects()).open(request, timeout=3):
            pass
    except urllib.error.HTTPError as exc:
        with exc:
            location = exc.headers.get("Location", "")
            prefix = BASE + "/tag/v"
            if exc.code in (301, 302, 303, 307, 308) and location.startswith(prefix):
                tag = location[len(prefix) :]
                version(tag)
                return tag
    raise UpdateError("未取得 GitHub 正式版本")


def offline():
    return os.environ.get("TIWENJING_OFFLINE") == "1"


def check(current=RELEASE):
    result = {"current": current, "status": "offline" if offline() else "unavailable"}
    if not offline():
        try:
            tag = latest()
            newer = version(tag) > version(current)
            result.update(
                status="available" if newer else "current", latest=tag, url=BASE + "/tag/v" + tag
            )
        except Exception:
            # DNS, proxy, TLS or service failures must never prevent a review.
            pass
    return result


def notice(info):
    if info["status"] != "available":
        return ""
    return f"题文镜 {info['current']} 可更新到 {info['latest']}（{info['url']}）。是否更新当前副本？默认不更新。"


def download(url, limit):
    with urllib.request.build_opener(Redirects()).open(url, timeout=20) as reply:
        data = reply.read(limit + 1)
    ensure(0 < len(data) <= limit, "附件大小异常")
    return data


def bundle(tag):
    version(tag)
    filename = f"{NAME}-{tag}.zip"
    prefix = BASE + "/download/v" + tag + "/"
    sums = download(prefix + "SHA256SUMS", 16384).decode("ascii")
    hashes = re.findall(r"^([a-f0-9]{64})  " + re.escape(filename) + "$", sums, re.M)
    ensure(len(hashes) == 1, "校验清单缺失或重复")
    raw = download(prefix + filename, LIMIT)
    ensure(hashlib.sha256(raw).hexdigest() == hashes[0], "SHA-256 校验失败")
    files = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        ensure(
            len(z.infolist()) <= 256 and sum(i.file_size for i in z.infolist()) <= LIMIT,
            "解压大小异常",
        )
        for entry in z.infolist():
            name = entry.filename.removeprefix(NAME + "/")
            ensure(
                entry.filename == NAME + "/" + name
                and re.fullmatch(r"[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*(?:\.[a-zA-Z0-9]+)?", name)
                and (entry.external_attr >> 16) & 0o170000 in (0, 0o100000)
                and name.casefold() not in {p.casefold() for p in files},
                "附件路径异常",
            )
            files[name] = z.read(entry)
    ensure(
        SHARED | {"SKILL.md", "scripts/review.py", "scripts/detector.py"} <= files.keys()
        and installed_version(files["scripts/review.py"]) == tag,
        "附件版本或文件不符",
    )
    return files


def installed_version(raw):
    match = re.search(rb'^RELEASE = "([0-9.]+)"$', raw, re.M)
    ensure(match, "未识别已安装版本")
    tag = match[1].decode("ascii")
    version(tag)
    return tag


def inspect(root):
    ensure(
        root.name == NAME and root.resolve() == root and root.is_dir(),
        "请选择实际安装目录，不能使用链接",
    )
    ensure(
        not (root.parent.parent / "tests/package_skill.py").exists()
        or root.parent.name != "skills",
        "源码请用 Git 更新，不能覆盖工作区",
    )
    path = root / "scripts/review.py"
    ensure(
        path.resolve() == path and path.is_file() and path.stat().st_size < LIMIT,
        "无法识别安装目录",
    )
    return installed_version(path.read_bytes())


def verify_tree(root, files):
    seen = set()

    def paths(directory):
        # Fail closed if a directory cannot be read. Never silently discard local folders.
        for item in directory.iterdir():
            ensure(not item.is_symlink(), "目录包含链接，已停止更新")
            if item.is_dir():
                prefix = item.relative_to(root).as_posix() + "/"
                ensure(
                    item.name == "__pycache__" or any(f.startswith(prefix) for f in files),
                    "存在额外目录，请先备份并手动合并",
                )
                yield from paths(item)
            else:
                yield item

    for path in paths(root):
        name = path.relative_to(root).as_posix()
        if path.name == ".DS_Store" or (
            path.parent.name == "__pycache__" and path.suffix == ".pyc"
        ):
            continue
        ensure(
            name in files
            and path.is_file()
            and path.stat().st_size == len(files[name])
            and path.read_bytes() == files[name],
            "存在本地修改或额外文件，请先备份并手动合并",
        )
        seen.add(name)
    ensure(seen == files.keys(), "当前安装不完整，已停止更新")


def lock_for(root):
    """Skills CLI 1.13.1 stores global and project provenance separately."""
    if root.parent.name != "skills" or root.parent.parent.name not in (".agents", ".claude"):
        return None
    base = root.parents[2]
    if base == Path.home().resolve():
        state = os.environ.get("XDG_STATE_HOME")
        return (Path(state) / "skills" if state else base / ".agents") / ".skill-lock.json"
    return base / "skills-lock.json"


def npx_entry(tag, global_scope, files):
    # Let the pinned Skills CLI generate the lock entry without running it in the user's project.
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        project = home / "project"
        project.mkdir()
        env = dict(
            os.environ,
            HOME=str(home),
            USERPROFILE=str(home),
            XDG_STATE_HOME=str(home / "state"),
            DISABLE_TELEMETRY="1",
            DO_NOT_TRACK="1",
            npm_config_ignore_scripts="true",
            GIT_TERMINAL_PROMPT="0",
        )
        cmd = ["npx", "-y", "skills@1.13.1", "add", REPO + "@v" + tag, "-a", "codex", "-y"]
        if global_scope:
            cmd.append("-g")
        subprocess.run(
            cmd,
            cwd=project,
            env=env,
            timeout=90,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=True,
        )
        location = (home if global_scope else project) / ".agents/skills" / NAME
        verify_tree(location, files)
        lock = (
            home / "state/skills/.skill-lock.json" if global_scope else project / "skills-lock.json"
        )
        entry = json.loads(lock.read_bytes())["skills"][NAME]
        ensure(entry["ref"] == "v" + tag and entry["source"] == REPO, "Skills CLI 来源不符")
        return entry


def prepare_lock(root, tag, files):
    lock = lock_for(root)
    if not lock or (not lock.exists() and not lock.is_symlink()):
        return None
    ensure(lock.resolve() == lock and lock.is_file(), "锁文件路径异常")
    original = lock.read_bytes()
    doc = json.loads(original)
    entry = doc["skills"].get(NAME)
    if entry is None:
        return None
    global_scope = lock.name == ".skill-lock.json"
    ensure(
        entry["source"] == REPO and doc["version"] == (3 if global_scope else 2),
        "技能来源或锁版本不符",
    )
    replacement = npx_entry(tag, global_scope, files)
    if global_scope and entry.get("installedAt"):
        replacement["installedAt"] = entry["installedAt"]
    doc["skills"][NAME] = replacement
    return lock, original, (json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode()


@contextmanager
def exclusive(path):
    # Hold only through the final swap. Honor the Skills CLI mutex for managed installs.
    with path.open("xb"):
        pass
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def write_lock(change):
    lock, original, updated = change
    with tempfile.NamedTemporaryFile(dir=lock.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_bytes(updated)
        ensure(lock.resolve() == lock and lock.read_bytes() == original, "锁文件已变化，已中止")
        tmp.replace(lock)
    finally:
        tmp.unlink(missing_ok=True)


def validate(stage, tag):
    report = subprocess.run(
        [sys.executable, "-E", "-B", "-S", str(stage / "tools/install.py"), "--check", str(stage)],
        cwd=stage,
        env=dict(os.environ, TIWENJING_OFFLINE="1"),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=75,
        check=True,
    )
    ensure(json.loads(report.stdout)["version"] == tag, "新版本自检失败")


def apply(root, approved):
    ensure(not offline(), "已启用离线模式")
    current = inspect(root)
    ensure(version(approved) > version(current), "只允许明确确认的更新版本")
    ensure(approved == latest(), "最新版本已变化，请重新确认")
    portable = (root / "tools/install.py").is_file()
    old = bundle(current)
    if not portable:
        old = {k: v for k, v in old.items() if k not in SHARED}
    verify_tree(root, old)
    new = bundle(approved)
    work = Path(tempfile.mkdtemp(prefix=".twj-", dir=root.parent))
    stage, backup = work / NAME, work / "previous"
    try:
        for name, data in new.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as out:
                out.write(data)
        validate(stage, approved)
        if not portable:
            for name in SHARED:
                (stage / name).unlink()
                del new[name]
            (stage / "tools").rmdir()
        change = prepare_lock(root, approved, new) if not portable else None
        verify_tree(stage, new)
        marker = Path(str(change[0]) + ".lock") if change else root.parent / ".twj-update.lock"
        with exclusive(marker):
            ensure(inspect(root) == current, "当前版本已变化，请重试")
            verify_tree(root, old)
            root.rename(backup)
            try:
                stage.rename(root)
                if change:
                    write_lock(change)
            except BaseException:
                if root.exists():
                    root.rename(stage)
                backup.rename(root)
                raise
        shutil.rmtree(backup, ignore_errors=True)
    finally:
        if not backup.exists():
            shutil.rmtree(work, ignore_errors=True)
    return {"status": "updated", "previous": current, "current": approved, "restart": True}


def interactive():
    info = check()
    question = notice(info)
    if not question:
        return
    print(question + " [y/N]", file=sys.stderr, flush=True)
    if sys.stdin.readline().strip().lower() not in ("y", "yes", "是"):
        return
    cwd = Path.cwd()
    try:
        apply(ROOT, info["latest"])
    except Exception as exc:
        message = str(exc) if isinstance(exc, UpdateError) else "更新失败，请检查网络及文件权限"
        print(message, file=sys.stderr)
        return
    print("已更新，正在使用新版本继续。", file=sys.stderr, flush=True)
    os.chdir(cwd)
    os.environ["TIWENJING_OFFLINE"] = "1"
    os.execv(
        sys.executable,
        [sys.executable, "-E", "-B", "-S", str(ROOT / "scripts/detector.py"), *sys.argv[1:]],
    )


def main():
    parser = argparse.ArgumentParser(
        allow_abbrev=False, description="查询题文镜正式版，只有确认具体版本才更新当前副本"
    )
    parser.add_argument("action", choices=["check", "apply"])
    parser.add_argument("--confirm", help="用户明确同意的目标版本号")
    parser.add_argument(
        "--target", type=Path, default=ROOT, help="已有题文镜目录，可用于首次升级旧版"
    )
    args = parser.parse_args()
    try:
        target = args.target.expanduser().absolute()
        if args.action == "apply":
            if not args.confirm:
                parser.error("请先询问用户，明确同意后才传 --confirm 版本号")
            result = apply(target, args.confirm)
        else:
            if args.confirm:
                parser.error("检查版本无需确认")
            result = check(RELEASE if target == ROOT else inspect(target))
    except Exception as exc:
        print(
            json.dumps(
                {
                    "status": "failed",
                    "message": str(exc)
                    if isinstance(exc, UpdateError)
                    else "网络、文件或自检异常，请核对安装目录与网络后重试",
                },
                ensure_ascii=False,
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
