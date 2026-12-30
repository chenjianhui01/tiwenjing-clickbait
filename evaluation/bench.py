"""Export a two-stage local blind set and score versioned JSONL judgments. No model calls."""

import argparse
import json
from collections import Counter
from pathlib import Path

from dataset import select

CATEGORIES = ((False, False), (True, False), (False, True), (True, True))
LABELS = ("未构成标题党", "诱导型", "误导型", "复合型")


def export(data, stage):
    for row in data:
        material = dict(id=row["id"], **row["input"])
        if stage == "display":
            material.pop("body", None)
        yield material


def read_answers(path, data):
    items = {x["id"]: x for x in data}
    answers = {}
    for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        raw = json.loads(line)
        if not isinstance(raw, dict) or not isinstance(raw.get("id"), str):
            raise ValueError(f"第 {i} 行缺少 id")
        key = raw["id"]
        if key not in items or key in answers:
            raise ValueError(f"第 {i} 行的 id 不在当前集或重复")
        if items[key]["anchor"]:
            level = raw["level"]
            if level is not None and (type(level) is not int or level not in range(5)):
                raise ValueError(f"第 {i} 行等级无效")
            answers[key] = level
        else:
            pair = tuple(raw[k] for k in "IM")
            if any(v is not None and type(v) is not bool for v in pair):
                raise ValueError(f"第 {i} 行 I/M 应为布尔值或 null")
            answers[key] = pair
    return answers


def ratio(a, b):
    return round(a / b, 5) if b else None


def decision(pair):
    if pair is None:
        return None
    if True in pair:
        return True
    return None if None in pair else False


def binary_metrics(pairs):
    known = [(a, b) for a, b in pairs if a is not None]
    conclusive = [(a, b) for a, b in known if b is not None]
    positive = sum(a is True for a, _ in known)
    tp = sum(a is True and b is True for a, b in known)
    fp = sum(a is False and b is True for a, b in known)
    return dict(
        known=len(known),
        positive=positive,
        answered=len(conclusive),
        coverage=ratio(len(conclusive), len(known)),
        true_positives=tp,
        false_positives=fp,
        false_negatives=sum(a is True and b is False for a, b in known),
        unknown_positive=sum(a is True and b is None for a, b in known),
        recall_all=ratio(tp, positive),
        precision=ratio(tp, tp + fp),
        false_positive_rate=ratio(fp, len(known) - positive),
    )


def kappa(pairs, distance):
    if not pairs:
        return None
    x, y = map(Counter, zip(*pairs))
    observed = sum(distance(a, b) for a, b in pairs)
    expected = sum(ax * by * distance(a, b) for a, ax in x.items() for b, by in y.items()) / len(
        pairs
    )
    return round(1 - observed / expected, 5) if expected else None


def aggregate(data, responses, reference=None):
    """Keep direction of comparison. Missing rows stay in coverage and agreement denominators."""
    cat = []
    grades = []
    difficult = []
    delta = []
    per_class = {}
    for row in data:
        key = row["id"]
        if reference is not None:
            expected = reference.get(key)
        else:
            expected = row["anchor"][1] if row["anchor"] else row["expected"]
        actual = responses.get(key)
        if row["anchor"]:
            grades.append((expected, actual))
        elif expected in CATEGORIES:
            cat.append((expected, actual))
        else:
            difficult.append((expected, actual))
        if (
            actual != expected
            or key not in responses
            or reference is not None
            and key not in reference
        ):
            delta.append(dict(id=key, expected=expected, actual=actual))
    valid = [(a, b) for a, b in cat if b in CATEGORIES]
    matches = sum(a == b for a, b in cat)
    f1s = []
    for key, label in zip(CATEGORIES, LABELS):
        tp = sum(a == b == key for a, b in cat)
        support = sum(a == key for a, b in cat)
        pos = sum(b == key for a, b in cat)
        f1 = ratio(2 * tp, support + pos)
        per_class[label] = dict(
            support=support, precision=ratio(tp, pos), recall=ratio(tp, support), f1=f1
        )
        if support:
            f1s.append(f1)
    pairs = [(x, y) for x, y in grades if x is not None and y is not None]
    unsupported = sum(
        b is not None and any(x is None and y is not None for x, y in zip(a, b))
        for a, b in difficult
        if a is not None
    )
    unclear = [(a, b) for a, b in difficult if a is not None]
    axis_rows = cat + unclear
    return {
        "total": len(data),
        "returned": len(responses),
        "missing": sorted({x["id"] for x in data} - responses.keys()),
        "overall": binary_metrics([(decision(a), decision(b)) for a, b in axis_rows]),
        "axes": {
            key: binary_metrics([(a[i], b[i] if b is not None else None) for a, b in axis_rows])
            for i, key in enumerate("IM")
        },
        "classification": dict(
            n=len(cat),
            conclusive=len(valid),
            matches=matches,
            coverage=ratio(len(valid), len(cat)),
            accuracy_all=ratio(matches, len(cat)),
            accuracy_when_conclusive=ratio(matches, len(valid)),
            kappa_conclusive=kappa(valid, lambda a, b: int(a != b)),
            macro_f1_supported=ratio(sum(f1s), len(f1s)),
            classes=per_class,
            false_positive_normal=ratio(
                sum(a == CATEGORIES[0] and decision(b) is True for a, b in cat),
                sum(a == CATEGORIES[0] for a, b in cat),
            ),
        ),
        "unresolved": dict(
            n=len(unclear),
            unsupported_answers=unsupported,
            agreement=ratio(sum(a == b for a, b in unclear), len(unclear)),
        ),
        "strength": dict(
            n=len(grades),
            paired=len(pairs),
            exact=ratio(sum(x == y for x, y in pairs), len(grades)),
            adjacent=ratio(sum(abs(x - y) <= 1 for x, y in pairs), len(grades)),
            mae_paired=ratio(sum(abs(x - y) for x, y in pairs), len(pairs)),
            quadratic_kappa=kappa(pairs, lambda a, b: (a - b) ** 2),
            crossing_rate={
                str(k): ratio(sum((x < k) != (y < k) for x, y in pairs), len(pairs))
                for k in (2, 3, 4)
            },
        ),
        "differences": delta,
    }


def compare(data, a, b):
    # Symmetric pairwise agreement including explicit nulls, never reward missing files.
    shared = a.keys() & b.keys()
    complete = [(a[k], b[k]) for k in sorted(shared) if a[k] in CATEGORIES and b[k] in CATEGORIES]
    levels = [(a[k], b[k]) for k in sorted(shared) if type(a[k]) is int and type(b[k]) is int]
    return dict(
        n=len(data),
        paired=len(shared),
        matches=sum(a[k] == b[k] for k in shared),
        agreement_all=ratio(sum(a[k] == b[k] for k in shared), len(data)),
        conclusive_pairs=len(complete),
        class_agreement=ratio(sum(x == y for x, y in complete), len(complete)),
        kappa=kappa(complete, lambda x, y: int(x != y)),
        level_pairs=len(levels),
        level_agreement=ratio(sum(x == y for x, y in levels), len(levels)),
        quadratic_kappa=kappa(levels, lambda x, y: (x - y) ** 2),
        differences=sorted(
            row["id"] for row in data if row["id"] not in shared or a[row["id"]] != b[row["id"]]
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("display", "full", "score", "compare", "inventory"))
    parser.add_argument(
        "--split", choices=("pilot", "dev", "calibration", "test", "all"), default="pilot"
    )
    parser.add_argument("paths", type=Path, nargs="*")
    args = parser.parse_intermixed_args()
    data = select(args.split)
    if len(args.paths) != dict(score=1, compare=2).get(args.task, 0):
        parser.error("score 需要一份答卷，compare 需要两份，其他命令无需答卷")
    if args.task in ("display", "full"):
        for row in export(data, args.task):
            print(json.dumps(row, ensure_ascii=False))
        return
    try:
        if args.task == "inventory":
            result = dict(
                n=len(data),
                groups=len({x["group"] for x in data}),
                splits=Counter(x["split"] for x in data),
                grades=sum(bool(x["anchor"]) for x in data),
            )
        else:
            rows = [read_answers(path, data) for path in args.paths]
            result = aggregate(data, *rows) if args.task == "score" else compare(data, *rows)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
