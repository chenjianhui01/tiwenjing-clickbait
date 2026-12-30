"""Create allow-listed release archives and validate extracted installs before promotion."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from html import unescape
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from install import NAME, RUNTIME_FLAGS, SKILL, check, source_files

DIST = ROOT / "dist"
SPECS = (
    "terminology",
    "clickbait-taxonomy",
    "detection-dimensions",
    "neutral-rewriting",
    "atomic-claims",
    "expectation-fulfillment",
    "numeric-tolerance",
    "multimodal-consistency",
    "disclosure-assessment",
    "evidence-assessment",
    "source-credibility",
    "forecast-assessment",
    "scoring-engine",
    "decision-rules",
    "verification-modes",
    "evaluation-methodology",
)
# Only reviewed text belongs here. Neither recursive git archives nor developer directories.
SOURCE = (
    ".gitignore",
    "README.md",
    "CHANGELOG.md",
    "docs/brand/hero.svg",
    "tests/test_brand.py",
    ".github/ISSUE_TEMPLATE/installation.md",
    ".github/ISSUE_TEMPLATE/judgment.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "docs/history.md",
    "docs/examples/try.md",
    "tests/test_onboarding.py",
    "LICENSE",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "docs/acceptance.md",
    "docs/phase7x.md",
    "docs/phase8x.md",
    "ruff.toml",
    "docs/README.md",
    "docs/decisions.md",
    "docs/design.md",
    "docs/release.md",
    "docs/validation.md",
    "docs/agent-experience.md",
    "docs/field-evaluation.md",
    "docs/examples/review-sheet.md",
    "docs/examples/partial-review.json",
    "docs/examples/partial-absence.json",
    "docs/examples/reviews.md",
    "research/cases.json",
    *(f"docs/specification/{i:02}-{name}.md" for i, name in enumerate(SPECS, 1)),
    "evaluation/README.md",
    "evaluation/boundaries57.tsv",
    "evaluation/boundaries58.md",
    "evaluation/anchors.tsv",
    "evaluation/families.tsv",
    "evaluation/edges.tsv",
    "evaluation/bench.py",
    "evaluation/paired.py",
    "evaluation/measure.py",
    "tests/test_paired.py",
    "evaluation/dataset.py",
    "evaluation/replay.py",
    *(
        f"evaluation/runs/{name}-{run}.jsonl"
        for name in ("frozen", "rater")
        for run in ("a", "b", "test", "more")
    ),
    *(
        f"evaluation/runs/score-{run}.json"
        for run in ("a", "b", "test", "all", "dev", "calibration")
    ),
    "evaluation/runs/compare-ab.json",
    "tests/package_skill.py",
    "tests/check_mcp_sdk.py",
    "tests/make_media_demo.py",
    "tests/test_annotation.py",
    "tests/test_agent_views.py",
    "tests/test_detector.py",
    "tests/test_binding.py",
    "tests/test_multimodal.py",
    "tests/test_media.py",
    "tests/test_bench.py",
    "tests/test_mcp.py",
    "tests/test_workflow.py",
    "tests/test_release.py",
    "tests/test_updates.py",
    "tests/test_invariants.py",
    "tests/fixtures/clip.srt",
    "tests/fixtures/clip.vtt",
    "tests/fixtures/media.json",
)


def source_manifest():
    entries = {name: ROOT / name for name in SOURCE}
    entries.update({str(file.relative_to(ROOT)): file for file in source_files().values()})
    return entries


# Only high-confidence field labels here. Private names stay off the distribution tree.
PRIVATE_FIELD = re.compile(
    r"(?:论文(?:题目|题名)|(?:校内|校外)?导师姓名|指导教师姓名|学号|学校代码|培养单位)"
    r"""['"\s*|_]*(?:[:=]|[0-9]{5,})"""
)


def check_research_fields(text):
    """Reject explicit identity fields without echoing the source or matched value."""
    decoded = unescape(unquote(text))
    decoded = re.sub(r"\\u([a-fA-F0-9]{4})", lambda m: chr(int(m[1], 16)), decoded)
    normalized = unicodedata.normalize("NFKC", decoded)
    if PRIVATE_FIELD.search(normalized):
        raise ValueError("疑似私人研究身份字段，请在本地复核分发文件")


def payload(files):
    content = {}
    approved = {**source_manifest(), **source_files()}
    for name, file in files.items():
        if approved.get(name) != file or name.startswith(("evaluation/field/", "tmp/", "dist/")):
            raise ValueError("文件与分发清单不符 " + name)
        if file.is_symlink() or file.resolve() != file or not file.is_file():
            raise ValueError("需核对发布路径 " + name)
        data = file.read_bytes()
        text = data.decode("utf8")
        if any(
            mark in text
            for mark in (str(Path.home()) + "/", str(ROOT), "PRIVATE KEY" + "-----", "\x00")
        ):
            raise ValueError("发布清单含本地信息 " + name)
        check_research_fields(name + "\n" + text)
        content[name] = data
    return content


def archive(output, folder, files):
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, content in sorted(files.items()):
            entry = zipfile.ZipInfo(folder + "/" + name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def extract(artifact, dest):
    with zipfile.ZipFile(artifact) as z:
        if z.testzip() is not None:
            raise ValueError("压缩包损坏")
        z.extractall(dest)


def run(path, *args):
    env = {**os.environ, "RUN_MEDIA_TESTS": "0", "TIWENJING_OFFLINE": "1"}
    return subprocess.check_output(
        [sys.executable, *RUNTIME_FLAGS, *args], cwd=path, env=env, timeout=120
    )


def release_directory(version):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z]+\.[0-9]+)?", version):
        raise ValueError("无效的分发版本号")
    return DIST / version


def build():
    version = run(SKILL, "scripts/detector.py", "--version").decode().strip()
    dist = release_directory(version)
    dist.mkdir(parents=True, exist_ok=True)
    base = ROOT / "tmp"
    base.mkdir(exist_ok=True)
    prefix = NAME + "-" + version
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        staging = Path(tmp)
        portable = staging / (prefix + ".zip")
        source = staging / (prefix + "-source.zip")
        for artifact, folder, files in (
            (portable, NAME, source_files()),
            (source, prefix, source_manifest()),
        ):
            body = payload(files)
            archive(artifact, folder, body)
            archive(staging / "repeat.zip", folder, body)
            if artifact.read_bytes() != (staging / "repeat.zip").read_bytes():
                raise ValueError("重复构建不一致")
            extract(artifact, staging)
        unpacked = staging / NAME
        report = check(unpacked)
        if report["version"] != version:
            raise ValueError("版本不匹配")
        args = ("scripts/detector.py", "review", "references/examples.json")
        if run(unpacked, *args) != run(SKILL, *args):
            raise ValueError("打包后样例输出不一致")
        tree = staging / prefix
        run(tree, "-m", "unittest", "discover", "-s", "tests")
        install = json.loads(run(tree, "tools/install.py", "--dest", str(staging / "isolated")))
        if install["version"] != version or check(Path(install["skill"]))["tools"] != 7:
            raise ValueError("独立安装验证失败")
        sums = staging / "SHA256SUMS"
        sums.write_text(
            "".join(
                hashlib.sha256(f.read_bytes()).hexdigest() + "  " + f.name + "\n"
                for f in (portable, source)
            ),
            encoding="ascii",
        )
        for f in (portable, source, sums):
            f.replace(dist / f.name)
        print((dist / "SHA256SUMS").read_text(), end="")
        print(
            "Verified clean installation, %d examples, %d MCP tools."
            % (report["examples"], report["tools"])
        )


if __name__ == "__main__":
    build()
