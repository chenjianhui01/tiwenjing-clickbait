"""Measure actual CLI output and process boundaries using existing sample reviews."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from statistics import median
from time import perf_counter

SKILL = Path(__file__).resolve().parents[1] / "skills" / "tiwenjing-clickbait"


def run(skill, view, rows):
    cmd = [sys.executable, "-B", "-S", str(skill / "scripts/detector.py"), "review", "--jsonl"]
    if view != "full":
        cmd.append("--" + view)
    return subprocess.check_output(cmd, input="".join(rows).encode()).decode()


def sample(skill):
    records = json.loads((skill / "references/examples.json").read_text())
    return [
        json.dumps(dict(records[i % len(records)], id=str(i + 1)), ensure_ascii=False) + "\n"
        for i in range(20)
    ]


def measure(skill, repeat, count):
    rows = sample(skill)
    result = {
        "rows": len(rows),
        "repeat": repeat,
        "python": sys.version.split()[0],
        "start": count((skill / "SKILL.md").read_text()),
        "views": {},
    }
    baseline = None
    for view in ("full", "compact", "reader", "creator"):
        output = run(skill, view, rows)
        values = list(map(json.loads, output.splitlines()))
        keys = ("id", "status", "category", "clickbait", "CBI", "CBI_bounds", "complete")
        decisions = [
            ([r[k] for k in keys], [r[k]["verdict"] if view == "full" else r[k] for k in "IM"])
            for r in values
        ]
        if baseline is None:
            baseline = decisions
        if len(values) != len(rows) or decisions != baseline:
            raise ValueError(view)
        result["views"][view] = count(output)
    output_compact = run(skill, "compact", rows)
    samples = {1: [], len(rows): []}
    for i in range(repeat):
        for size in list(samples)[:: 1 if i % 2 == 0 else -1]:
            start = perf_counter()
            text = "".join(
                run(skill, "compact", rows[j : j + size]) for j in range(0, len(rows), size)
            )
            samples[size].append((perf_counter() - start) * 1000)
            if text != output_compact:
                raise ValueError(size)
    result["median_ms_by_rows_per_call"] = {k: round(median(v), 2) for k, v in samples.items()}
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--tokens", action="store_true", help="optional tiktoken o200k_base, may fetch dictionary"
    )
    p.add_argument("--skill", type=Path, default=SKILL)
    p.add_argument("--repeat", type=int, default=5)
    args = p.parse_args()
    if args.repeat < 1:
        p.error("repeat must be positive")

    def count(s):
        return len(s.encode())

    if args.tokens:
        import tiktoken

        encoding = tiktoken.get_encoding("o200k_base")

        def count(s):
            return len(encoding.encode_ordinary(s))

    data = measure(args.skill, args.repeat, count)
    print(json.dumps(dict(unit="o200k_base" if args.tokens else "bytes", **data), indent=2))
