"""Compare two versions with two readers each, aligned by source ID. No score imputation."""

import argparse
import json
from pathlib import Path
from statistics import mean, median

AXES = ("clickbait", "I", "M")


def result(row):
    """Normalize a complete detector review to the four outputs needed for comparison."""
    obj = row.get("result", row)
    item = {"clickbait": obj["clickbait"], "CBI": obj["CBI"]}
    for key in ("I", "M"):
        item[key] = obj[key]["verdict"]
    for k in AXES:
        if item[k] is not None and type(item[k]) is not bool:
            raise ValueError(k)
    x = item["CBI"]
    if x is not None and (type(x) not in (int, float) or not 0 <= x <= 100):
        raise ValueError("CBI")
    return item


def pair(a, b):
    known = [k for k in AXES if None not in (a[k], b[k])]
    reverse = [k for k in known if a[k] != b[k]]
    single = [k for k in AXES if (a[k] is None) != (b[k] is None)]
    x, y = a["CBI"], b["CBI"]
    return dict(
        reverse=reverse,
        major=bool(reverse),
        one_unknown=single,
        resolved=len(known) == 3,
        one_score=(x is None) != (y is None),
        gap=None if x is None or y is None else round(abs(x - y), 8),
    )


def gaps(items):
    values = {k: r["gap"] for k, r in items.items() if r["gap"] is not None}
    largest = max(values.values(), default=None)
    return dict(
        n=len(values),
        ids=list(values),
        maximum=largest,
        where=[k for k, v in values.items() if v == largest],
        mean=round(mean(values.values()), 4) if values else None,
        median=median(values.values()) if values else None,
        equal=sum(x == 0 for x in values.values()),
        ge30=sum(x >= 30 for x in values.values()),
        ge40=sum(x >= 40 for x in values.values()),
    )


def compare(cohort):
    """cohort[id] = [old1, old2, new1, new2], each a review or annotate result."""
    if not cohort:
        raise ValueError("empty cohort")
    rows = {}
    for key, reviews in cohort.items():
        a, b, c, d = map(result, reviews)
        rows[key] = dict(old=pair(a, b), new=pair(c, d))
    scored = [k for k, row in rows.items() if all(r["gap"] is not None for r in row.values())]
    resolved = [k for k, row in rows.items() if all(r["resolved"] for r in row.values())]
    summary = dict(n=len(rows), resolved=resolved, scored=scored, rows=rows)
    for name in ("old", "new"):
        items = {k: r[name] for k, r in rows.items()}
        info = {
            f: [k for k, r in items.items() if r[f]]
            for f in ("major", "one_unknown", "one_score", "resolved")
        }
        info["opposite"] = {
            axis: [k for k, r in items.items() if axis in r["reverse"]] for axis in AXES
        }
        info["asymmetric"] = {
            axis: [k for k, r in items.items() if axis in r["one_unknown"]] for axis in AXES
        }
        info["major_common"] = [k for k in resolved if items[k]["major"]]
        info["scores"] = gaps(items)
        info["common"] = gaps({k: items[k] for k in scored})
        summary[name] = info
    old, new = summary["old"], summary["new"]

    def changes(field):
        a, b = set(old[field]), set(new[field])
        return dict(removed=sorted(a - b), added=sorted(b - a), persistent=sorted(a & b))

    summary["changes"] = {k: changes(k) for k in ("major", "one_unknown", "one_score")}
    summary["lost_scores"] = sorted(set(old["scores"]["ids"]) - set(scored))
    summary["added_scores"] = sorted(set(new["scores"]["ids"]) - set(scored))
    summary["joint_improvement"] = bool(
        scored
        and len(new["major"]) < len(old["major"])
        and new["common"]["maximum"] < old["common"]["maximum"]
        and new["scores"]["n"] >= old["scores"]["n"]
        and len(new["one_unknown"]) <= len(old["one_unknown"])
        and len(new["one_score"]) <= len(old["one_score"])
    )
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "jsonl", type=Path, help="Each row contains a unique id and reviews [old1,old2,new1,new2]."
    )
    batch = {}
    for row in map(json.loads, p.parse_args().jsonl.read_text(encoding="utf-8").splitlines()):
        if row["id"] in batch:
            raise ValueError("duplicate id")
        batch[row["id"]] = row["reviews"]
    print(json.dumps(compare(batch), ensure_ascii=False, indent=2))
