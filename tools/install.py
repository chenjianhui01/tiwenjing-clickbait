"""试用题文镜的标题党检测示例，安装项目级 Skill，或检查已有副本。"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "tiwenjing-clickbait"
SKILL = ROOT if (ROOT / "SKILL.md").is_file() else ROOT / "skills" / NAME
HOSTS = {"codex": ".agents", "claude": ".claude", "gemini": ".gemini"}
FILES = (
    "SKILL.md",
    "agents/openai.yaml",
    "assets/logo.svg",
    "references/anchors.md",
    "references/decision.md",
    "references/format.md",
    "references/workflow.md",
    "references/examples.json",
    "references/plan.json",
    "references/timeline.json",
    "references/binding.json",
    "references/annotation.md",
    "references/annotation.json",
    "references/hierarchy.json",
    "scripts/annotation.py",
    "scripts/agent_views.py",
    "scripts/binding.py",
    "scripts/captions.py",
    "scripts/collect.py",
    "scripts/detector.py",
    "scripts/induction.py",
    "scripts/mcp_server.py",
    "scripts/media.py",
    "scripts/planning.py",
    "scripts/provenance.py",
    "scripts/review.py",
    "scripts/verification.py",
    "scripts/updates.py",
)
RUNTIME_FLAGS = ["-E", "-B", "-S", "-X", "utf8"]


def source_files():
    shared = ("LICENSE", "START.html", "tools/install.py")
    return {**{f: SKILL / f for f in FILES}, **{f: ROOT / f for f in shared}}


def install(parent, *, verify=False):
    parent = parent.expanduser().resolve()
    target = parent / NAME
    if SKILL in target.parents or target == SKILL:
        raise ValueError("请把目标项目放在当前技能目录外")
    target.mkdir(parents=True, exist_ok=False)
    created = []
    directories = {target}
    try:
        for name, src in source_files().items():
            out = target / name
            out.parent.mkdir(parents=True, exist_ok=True)
            directories.add(out.parent)
            with src.open("rb") as data, out.open("xb") as stream:
                created.append(out)
                shutil.copyfileobj(data, stream)
        return check(target) if verify else target
    except Exception:
        # Only roll back files created by this invocation. Never delete an existing tree.
        for path in reversed(created):
            path.unlink(missing_ok=True)
        for directory in sorted(directories, key=lambda d: len(d.parts), reverse=True):
            if not any(directory.iterdir()):
                directory.rmdir()
        raise


def project(root, host):
    root = root.expanduser().resolve()
    if not root.is_dir() or root in (Path.home().resolve(), Path(root.anchor)):
        raise ValueError("请指定已有的项目目录，请勿使用主目录或磁盘根目录")
    parent = root / HOSTS[host] / "skills"
    target = parent / NAME
    for path in (parent.parent, parent, target):
        if path.is_symlink() or path.resolve() != path:
            raise ValueError("项目安装路径含链接，请选择独立的普通目录")
        if path.exists() and not path.is_dir():
            raise ValueError(f"安装路径已被文件占用 {path}")
    if target.exists():
        return "已核验现有副本，未覆盖", check(target)
    return "已安装并通过自检", install(parent, verify=True)


def check(target):
    """Verify known files before launching anything from a copy."""
    if target.expanduser().is_symlink():
        raise ValueError("安装目录不能是符号链接")
    target = target.expanduser().resolve()
    if not target.is_dir():
        raise ValueError(f"找不到安装目录 {target}，请确认路径以 {NAME} 结尾")
    files = source_files()
    actual = set()
    for path in target.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError("安装目录包含符号链接或特殊文件")
        if path.is_file() and path.name != ".DS_Store":
            actual.add(path.relative_to(target).as_posix())
    if actual != set(files):
        raise ValueError("安装文件缺失或多出文件，请保留原目录，先在新目录试装")
    for name, src in files.items():
        if (target / name).read_bytes() != src.read_bytes():
            raise ValueError("文件与源版本不一致 " + name)
    python = [sys.executable, *RUNTIME_FLAGS]
    cli = [*python, str(target / "scripts/detector.py")]

    def run(args, data=None):
        return subprocess.run(
            args,
            cwd=target,
            input=data,
            capture_output=True,
            check=True,
            timeout=20,
            env=dict(os.environ, TIWENJING_OFFLINE="1"),
        ).stdout

    version = run([*cli, "--version"]).decode().strip()
    reviews = [
        json.loads(line) for line in run([*cli, "review", "references/examples.json"]).splitlines()
    ]
    if len(reviews) != 11 or any("error" in row for row in reviews):
        raise ValueError("样例复算失败")
    bound = json.loads(run([*cli, "review", "references/binding.json"]))
    if (
        bound["av_checks"]["label"]["state"] != "reachable"
        or bound["D6_by_path"]["extra"]["level"] != 4
    ):
        raise ValueError("音画与路径复算失败")
    summary = json.loads(run([*cli, "review", "--compact", "references/binding.json"]))
    if summary.get("D6_by_path") != {"demo": 0, "extra": 4} or "evidence" in summary:
        raise ValueError("精简输出检查失败")
    for view in ("reader", "creator"):
        report = json.loads(run([*cli, "review", "--" + view, "references/binding.json"]))
        if (
            report.get("answer") != bound["answer"]
            or report.get("CBI") != bound["CBI"]
            or "evidence" in report
            or ("neutral" in report) != (view == "creator")
        ):
            raise ValueError("场景视图检查失败 " + view)
    annotated = json.loads(run([*cli, "annotate", "references/annotation.json"]))
    if annotated["result"] != json.loads(
        run([*cli, "review", "-"], json.dumps(annotated["result"]["evidence"]).encode())
    ):
        raise ValueError("标注核对与普通复算不一致")
    layered = json.loads(run([*cli, "annotate", "references/hierarchy.json"]))
    if (
        layered["findings"]["offline"]["state"] != "met"
        or len(layered["result"]["evidence"]["claims"]) != 1
    ):
        raise ValueError("条件与独立承诺检查失败")
    comparison = json.loads(run([*cli, "compare", "references/timeline.json"]))
    if comparison["after"]["verification"]["forecasts"]["p"]["outcome"] != "missed":
        raise ValueError("时间复核失败")
    server = [*python, str(target / "scripts/mcp_server.py")]
    requests = [
        dict(
            jsonrpc="2.0",
            id=1,
            method="initialize",
            params=dict(
                protocolVersion="2025-11-25",
                clientInfo=dict(name="self-check", version="1"),
                capabilities={},
            ),
        ),
        dict(jsonrpc="2.0", method="notifications/initialized"),
        dict(jsonrpc="2.0", id=2, method="tools/list"),
        dict(
            jsonrpc="2.0",
            id=3,
            method="tools/call",
            params=dict(name="clickbait_review", arguments={"record": bound["evidence"]}),
        ),
    ]
    output = run(server, ("".join(json.dumps(r) + "\n" for r in requests)).encode())
    handshake, listing, reply = [json.loads(line)["result"] for line in output.splitlines()]
    if (
        handshake["serverInfo"]["name"] != NAME
        or handshake["serverInfo"]["version"] != version
        or len(listing["tools"]) != 7
        or "clickbait_annotate" not in {t["name"] for t in listing["tools"]}
        or reply["structuredContent"] != bound
    ):
        raise ValueError("MCP 自检失败")
    return dict(
        skill=str(target),
        version=version,
        examples=len(reviews),
        tools=len(listing["tools"]),
        mcpServers={NAME: dict(command=server[0], args=server[1:])},
    )


def demo():
    """Read only the distributed synthetic examples, using the same CLI as the host."""
    process = subprocess.run(
        [
            sys.executable,
            *RUNTIME_FLAGS,
            str(SKILL / "scripts/detector.py"),
            "review",
            "--summary",
            str(SKILL / "references/examples.json"),
        ],
        check=True,
        capture_output=True,
        timeout=20,
    )
    rows = {r["id"]: r for r in map(json.loads, process.stdout.splitlines())}
    print("题文镜  ·  合成样例复算  ·  未安装或更改配置")
    print("同一句标题「这款剪辑软件今天起全面免费」")
    for key in ("A", "B", "G", "V"):
        row = rows[key]
        if key == "G":
            print("\n标题加上「不转发就没有良心」，正文未取得")
        if key == "V":
            print("\n视频封面「所有人永久免费」与 00:42 口播、00:46 付款页")
        points = row["CBI"]
        score = f"指数 {points:g}" if points is not None else "缺少完整指数"
        print(f"  {key}  {row['label']}  ·  {score}\n     {row['answer']}")
    print("\n打开 START.html 复制提问，交给已加载本技能的 Agent。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    opts = parser.add_mutually_exclusive_group(required=True)
    opts.add_argument("--demo", action="store_true", help="只复算内置合成样例，不安装")
    opts.add_argument("--project", type=Path, help="安装至已有项目，再次执行只核验")
    opts.add_argument("--dest", type=Path, help="自选父目录，新建 tiwenjing-clickbait 并输出 JSON")
    opts.add_argument(
        "--check", type=Path, help="与原包比对，传入已安装的 tiwenjing-clickbait 目录"
    )
    parser.add_argument("--host", choices=HOSTS, help="项目宿主，默认 codex")
    parser.add_argument("--json", action="store_true", help="项目安装也输出机器可读的自检结果")
    args = parser.parse_args()
    if args.host and not args.project:
        parser.error("--host 需搭配 --project")
    if args.demo and args.json:
        parser.error("--demo 仅提供中文展示，需 JSON 时用 detector.py review --summary")
    if sys.version_info < (3, 9):
        parser.error("需要 Python 3.9 或更高版本")
    try:
        if args.demo:
            demo()
            return
        if args.project:
            action, report = project(args.project, args.host or "codex")
            if not args.json:
                print(f"题文镜  ·  {action}  ·  {report['version']}")
                print(f"Skill 目录  {report['skill']}")
                print(f"验证通过  {report['examples']} 条样例  ·  {report['tools']} 个 MCP 工具")
                print("在该项目重新打开 Agent，查看技能列表并试问")
                print(f"使用 {NAME} 检查标题“全面免费”和正文“新用户仅免费七天”。")
                return
        else:
            report = install(args.dest, verify=True) if args.dest else check(args.check)
    except FileExistsError:
        parser.error("目标已存在，不会覆盖。请选择新目录，或用 --check 校验现有安装")
    except subprocess.TimeoutExpired:
        parser.error("自检超时，请检查本地 Python 环境后重试")
    except subprocess.CalledProcessError as exc:
        parser.error(
            f"示例或自检程序执行失败（退出码 {exc.returncode}），请核对解压文件和 Python 版本"
        )
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
