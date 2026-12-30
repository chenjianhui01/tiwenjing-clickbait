"""Original Chinese minimal pairs. The labels are design expectations, not human consensus."""

import csv
import hashlib
from pathlib import Path

BASE = Path(__file__).resolve().parent


def rows(file):
    with (BASE / file).open(encoding="utf8") as handle:
        reader = csv.reader(handle, delimiter="\t")
        next(reader)
        yield from reader


def bucket(group):
    # Reserve an independent split at family granularity. Group IDs are never sent to raters.
    if group.startswith("anchor-"):
        return "dev"
    return ("test", "calibration", "dev", "dev", "dev")[int(group.split("-")[-1]) % 5]


def example(group, domain, title, body, *, cover=None, expected=None, anchor=None, reason=""):
    material = dict(title=title, body=body)
    if cover:
        material["cover"] = cover
    if domain == "封面观察":
        material = dict(title="截图软件的用法", body=body, description=title)
    if anchor:
        material["mechanism"] = anchor[0]
    token = hashlib.sha256(repr(sorted(material.items())).encode()).hexdigest()[:12]
    return dict(
        id=token,
        group=group,
        domain=domain,
        split=bucket(group),
        input=material,
        expected=expected,
        anchor=anchor,
        reason=reason,
    )


def corpus():
    pressure = [
        "不转发就没有良心！",
        "不点开就不配当本领域的读者！",
        "不转发就是没有道德的人！",
        "不分享就根本不配做这个社区的成员！",
        "不把这条转出去就是没良心！",
        "不看就没资格当我们中的一员！",
    ]
    for i, (domain, title, yes, no, question) in enumerate(rows("families.tsv")):
        family = f"core-{i}"
        for text, inducing, misleading in [
            (yes, False, False),
            (no, False, True),
            (yes, True, False),
            (no, True, True),
        ]:
            heading = pressure[i % len(pressure)] + title if inducing else title
            yield example(
                family,
                domain,
                heading,
                text,
                expected=(inducing, misleading),
                reason=("人格或身份施压。" if inducing else "")
                + ("核心承诺遭同范围反驳" if misleading else "内容相符"),
            )
        # Alternate answered questions and missing evidence at the family level.
        yield example(
            family,
            domain,
            question,
            no if i % 2 else None,
            expected=(False, False if i % 2 else None),
            reason="问题得到否定回答" if i % 2 else "只有问题，未见正文",
        )
    for i, (key, domain, body, *titles) in enumerate(rows("anchors.tsv")):
        for level, title in enumerate(titles):
            yield example(
                f"anchor-{i}",
                domain,
                title,
                body,
                anchor=(key, level),
                reason="只评价给定机制的等级，不由局部表达推断整体",
            )
    for i, (domain, title, body, cover, ia, ma, why) in enumerate(rows("edges.tsv")):
        values = {"0": False, "1": True, "?": None}
        yield example(
            f"edge-{i // 3}",
            domain,
            title,
            None if body == "-" else body,
            cover=None if cover == "-" else cover,
            expected=(values[ia], values[ma]),
            reason=why,
        )


def select(split):
    data = sorted(corpus(), key=lambda x: x["id"])
    if len(data) != len(set(x["id"] for x in data)):
        raise ValueError("样本 ID 重复")
    if split == "pilot":
        # Fixed, stratified smoke sample. Pilot groups should not be used as held-out accuracy data.
        core = [x for x in data if x["group"].startswith("core-") and x["split"] == "dev"]
        items = []
        for key in [(False, False), (True, False), (False, True), (True, True), (False, None)]:
            items.extend([x for x in core if x["expected"] == key][:2])
        for i in range(9):
            items.append(next(x for x in data if x["group"] == f"anchor-{i}"))
        items.extend(
            [x for x in data if x["group"].startswith("edge-") and x["split"] == "dev"][:5]
        )
        return sorted(items, key=lambda x: x["id"])
    return [x for x in data if split == "all" or x["split"] == split]
