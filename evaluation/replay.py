"""Replay the published Codex pilot, repeat and split reports without a model or network."""

import argparse
import hashlib
import json
from pathlib import Path

from bench import aggregate, compare, read_answers
from dataset import select

RUNS = Path(__file__).resolve().parent / "runs"
CORPUS_SHA256 = "75dbbe585cbeec29a80695af9fb4cca59876344ca883c63fe3b7f9d45a20757c"


def read_run(name, rows):
    ids = [row["id"] for row in rows]
    for kind, field in [("frozen", "expectation"), ("rater", "reason")]:
        path = RUNS / f"{kind}-{name}.jsonl"
        entries = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
        if [item["id"] for item in entries] != ids:
            raise ValueError(f"{path.name} 的作品 ID 或顺序不符")
        if not all(isinstance(item.get(field), str) and item[field].strip() for item in entries):
            raise ValueError(f"{path.name} 缺少 {field}")
    return read_answers(RUNS / f"rater-{name}.jsonl", rows)


def reports():
    rows = select("all")
    canonical = json.dumps(rows, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    if hashlib.sha256(canonical).hexdigest() != CORPUS_SHA256:
        raise ValueError("当前数据与评测时的版本不同，请保留历史评测")
    pilot = select("pilot")
    held = select("test")
    a, b = read_run("a", pilot), read_run("b", pilot)
    test = read_run("test", held)
    other = [r for r in rows if r["id"] not in b and r["id"] not in test]
    combined = {**b, **test, **read_run("more", other)}
    if len(combined) != len(rows):
        raise ValueError("答卷缺失或重叠")
    yield "compare-ab", compare(pilot, a, b)
    yield "score-a", aggregate(pilot, a)
    yield "score-b", aggregate(pilot, b)
    for split in ("dev", "calibration", "test", "all"):
        data = select(split)
        yield "score-" + split, aggregate(data, {r["id"]: combined[r["id"]] for r in data})


def replay(write=False):
    results = {}
    for key, result in reports():
        path = RUNS / (key + ".json")
        serialized = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if write:
            path.write_text(serialized, encoding="utf8")
        elif json.loads(serialized) != json.loads(path.read_text(encoding="utf8")):
            raise ValueError(path.name + " 与原始答卷重算结果不符")
        results[key] = result
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate the bundled score files")
    records = replay(write=parser.parse_args().write)
    for key, row in records.items():
        if "classification" not in row:
            print(key, row["matches"], "/", row["n"])
        else:
            print(key, "returned", row["returned"], "differences", len(row["differences"]))
