"""Local CLI. prepare never guesses semantics. review takes annotated records."""

import argparse
import json
import math
import sys
from contextlib import nullcontext

from review import RELEASE, VERSION, obj, require, review, string


def draft(data):
    obj(data, "id title", "body bind", "input")
    sources = {"T": dict(stage="display", at="标题", quote=string(data["title"], "title"))}
    if data.get("body") is not None:
        sources["B"] = dict(stage="content", at="正文", quote=string(data["body"], "body"))
    row = dict(
        version=VERSION,
        id=string(data["id"], "id"),
        entry="原作",
        mode="standard" if "B" in sources else "quick",
        scope=dict(
            sensory="na",
            display_complete=False,
            content_complete=False,
            pending=[dict(axis=k, state="missing", reason="尚未完成核查") for k in "IM"],
        ),
        sources=sources,
        neutral=None,
        answer=None,
        readings=[],
        claims={},
        issues={},
    )
    if "bind" in data:
        from agent_views import bind_draft

        return bind_draft(row, data["bind"])
    return row


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "重复 JSON 键 " + key)
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError("非法 JSON 数字 " + value)


def finite_float(value):
    number = float(value)
    require(math.isfinite(number), "浮点数超过范围")
    return number


def loads(text):
    data = json.loads(
        text, object_pairs_hook=unique, parse_constant=invalid_constant, parse_float=finite_float
    )
    # Reject unpaired escaped UTF-16 surrogates before writing to UTF-8 streams.
    json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf8")
    return data


def dispatch(action, data, view="full"):
    if action == "annotate":
        from annotation import annotate

        return annotate(data)
    if action == "prepare":
        return draft(data)
    if action == "review":
        from agent_views import project

        return project(review(data), view)
    if action == "plan":
        from planning import plan

        return plan(data)
    if action == "captions":
        from captions import caption_report

        obj(data, "text", "allow_empty_vtt")
        return caption_report(**data)
    if action == "compare":
        from verification import timeline

        obj(data, "before after")
        return timeline(data["before"], data["after"])
    raise ValueError("unknown action")


def rows(stream, lines):
    if lines:
        for i, line in enumerate(stream, 1):
            if line.strip():
                yield i, line
    else:
        yield 1, stream.read()


def brief_fulfillment(result):
    f = result["M"]["fulfillment"]
    if f["bounds"] is None:
        return
    for key, claim in result["evidence"]["claims"].items():
        if "count" in claim:
            c = claim["count"]
            total, valid, unknown = c["total"], c["valid"], c["unknown"]
            if total == unknown:
                counts = f"共 {total} 项，全部待核"
            else:
                counts = (
                    f"共 {total} 项，已核符合 {valid} 项，已核不符 {total - valid - unknown} 项，"
                    f"待核 {unknown} 项"
                )
            print("清单", key, claim["text"], counts)
        elif claim["f"] is None:
            print("待核承诺", key, claim["text"])
    known = "未知" if f["checked_percent"] is None else str(f["checked_percent"]) + "%"
    print("整体兑现范围(%)", f["bounds"], "承诺覆盖率", str(f["coverage"]) + "%")
    print("仅已核部分兑现率" if f["pending"] else "已核兑现率", known)


def brief(result):
    category = result["category"] or (
        "已确认标题党，类型待核" if result["clickbait"] else result["status"]
    )
    print(f"{result['id']} · {result['entry']} · {result['mode']} · {category}")
    if "binding" in result:
        binding = result["binding"]
        path = result["paths"][binding["path"]]
        print(
            "绑定", binding["work"], "路径", binding["path"], path["label"], "范围", path["scope"]
        )
    print(result["answer"])
    for axis in "IM":
        item = result[axis]
        value = item["score"] if item["score"] is not None else item["bounds"]
        print(axis, {True: "是", False: "否", None: "未知"}[item["verdict"]], value)
    print("CBI", result["CBI"] if result["CBI"] is not None else result["CBI_bounds"])
    m = result["M"]
    if m["confirmed_grade"] is not None:
        print("已核偏差等级", "M" + str(m["confirmed_grade"]))
    brief_fulfillment(result)
    for check in result.get("av_checks", {}).values():
        state = {
            "aligned": "一致",
            "unresolved": "冲突待核",
            "reachable": "冲突，有可达更正",
            "unreachable": "冲突，更正不可达",
        }[check["state"]]
        print("音画", check["path"], state, check["reason"])
    for item in ([result["D6"]] if result["D6"] else []) + result["evidence"].get(
        "path_consumption", []
    ):
        print("D6", item.get("path", ""), item["level"], item["reason"])
    record = result["evidence"]
    sources = record["sources"]
    for key, src in sources.items():
        if "origin" in src:
            print(
                f"[{key}] {src['path']} · {src['origin']} · {src['observed_at']} · "
                f"{src['at']}  {src['quote']}"
            )
        else:
            print(f"[{key}] {src['at']}  {src['quote']}")
    multiple = len(record["readings"]) > 1
    for n, (r, detail) in enumerate(zip(record["readings"], result["I"]["readings"]), 1):
        if multiple:
            print(f"解释 {n}（仅此读法）", "有成立路径" if detail["paths"] else "无成立路径")
        if detail["paths"]:
            print("该解释路径" if multiple else "诱导成立路径", ", ".join(detail["paths"]))
        for key, signal in r["signals"].items():
            print(key, detail["levels"][key], signal["reason"])
    if multiple:
        print("各解释汇总 I", {True: "是", False: "否", None: "未知"}[result["I"]["verdict"]])
    for key, mark in record.get("rechecks", {}).items():
        print("复核", key, mark["finding"], ",".join(mark["refs"]), mark["reason"])
    for key, issue in record["issues"].items():
        print("偏差", key, issue["reason"], "建议", issue["correction"])
    for group in record.get("joint", {}).values():
        print("共同影响", group["core_effect"])
    if result.get("verification"):
        internal_only = record["verification"]["published"] is None
        if internal_only:
            print("发布时间未知，仅核对作品内部材料")
        for key, check in result["verification"]["checks"].items():
            if internal_only:
                print(
                    key, "内部", check["internal"], record["verification"]["checks"][key]["reason"]
                )
                continue
            print(
                key,
                "内部",
                check["internal"],
                "发布时外部",
                check["external"],
                "综合",
                check["support_status"],
                "后续",
                check["later"],
            )
        for key, prediction in result["verification"]["forecasts"].items():
            print(key, "预测", prediction["outcome"], "语气变化", prediction["delta"])
    for item in result["pending"]:
        print("待核", item["axis"], item["reason"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=RELEASE)
    parser.add_argument(
        "action", choices=("annotate", "prepare", "review", "plan", "captions", "compare")
    )
    parser.add_argument("path", nargs="?", default="-", help="JSON object/array, or - for stdin")
    parser.add_argument("--jsonl", action="store_true", help="one input object per line")
    views = parser.add_mutually_exclusive_group()
    views.add_argument("--brief", action="store_true", help="human-readable review")
    views.add_argument(
        "--compact", action="store_true", help="routing metadata without source text"
    )
    views.add_argument(
        "--audit", action="store_true", help="include claim and evidence pointers for a second pass"
    )
    for view, hint in (
        ("summary", "short answer with limits, locators and revision leads"),
        ("triage", "compact routing with a label for open subtypes and M2"),
    ):
        views.add_argument(
            "--" + view, action="store_const", dest="audience", const=view, help=hint
        )
    views.add_argument(
        "--reader",
        action="store_const",
        dest="audience",
        const="reader",
        help="answer, reasons and evidence locations",
    )
    views.add_argument(
        "--creator",
        action="store_const",
        dest="audience",
        const="creator",
        help="reader view plus neutral comparison and corrections",
    )
    # Hosts often place options between the action and the optional input path.
    args = parser.parse_intermixed_args()
    view = "compact" if args.compact else "audit" if args.audit else args.audience or "full"
    if (args.brief or view != "full") and args.action != "review":
        parser.error("output views are only available for review")
    # Never read a confirmation from evidence, JSONL, a pipe or a redirected job.
    if (
        args.path != "-"
        and not args.jsonl
        and all(s.isatty() for s in (sys.stdin, sys.stdout, sys.stderr))
    ):
        from updates import interactive

        interactive()
    errors = count = 0

    def report(location, message, row=None):
        nonlocal errors
        errors += 1
        err = dict(position=location, error=str(message))
        if isinstance(row, dict) and type(row.get("id")) is str:
            err["id"] = row["id"]
        print(json.dumps(err, ensure_ascii=False), file=sys.stderr if args.brief else sys.stdout)

    try:
        with (
            nullcontext(sys.stdin) if args.path == "-" else open(args.path, encoding="utf-8")
        ) as stream:
            for number, text in rows(stream, args.jsonl):
                try:
                    data = loads(text)
                except (ValueError, RecursionError) as exc:
                    report(number, exc)
                    continue
                records = data if not args.jsonl and isinstance(data, list) else [data]
                for row in records:
                    count += 1
                    try:
                        result = dispatch(args.action, row, view)
                        if args.brief:
                            brief(result)
                        else:
                            print(json.dumps(result, ensure_ascii=False, allow_nan=False))
                    except (ValueError, RecursionError, OverflowError) as exc:
                        report(number if args.jsonl else count, exc, row)
    except (OSError, UnicodeError) as exc:
        report(count + 1, exc)
    if not count and not errors:
        report(1, "输入为空")
    return 2 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
