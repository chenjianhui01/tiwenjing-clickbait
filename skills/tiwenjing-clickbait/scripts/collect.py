"""Collect local media evidence in a fresh directory. Exit 1 on partial results."""

import argparse
import json
import sys
from pathlib import Path

from detector import draft, loads
from media import inspect, validate_assets
from provenance import UNREVIEWED
from review import obj, require, string


def collect(data, root, out):
    obj(data, "id title entry assets", "body bind", "manifest")
    entry = string(data["entry"], "entry")
    validate_assets(data["assets"])
    fields = {k: data[k] for k in ("id", "title", "body") if k in data}
    if "bind" in data:
        bind = obj(data["bind"], name="bind")
        require(bind.get("entry", entry) == entry, "bind.entry 与清单入口不一致")
        fields["bind"] = {**bind, "entry": entry}
    row = draft(fields)
    row["entry"] = entry
    root = root.resolve()
    out.mkdir(parents=True, exist_ok=False, mode=0o700)
    index = {}
    row["materials"] = {}
    for spec in data["assets"]:
        key = spec["id"]
        try:
            result = inspect(root, spec, out)
        except (ValueError, OSError, OverflowError, SyntaxError, RuntimeError) as exc:
            result = dict(
                kind=spec["kind"],
                stage=spec["stage"],
                status="unavailable",
                warnings=[str(exc)],
                observations={},
            )
        index[key] = result
        row["materials"][key] = {
            k: result[k] for k in ("kind", "stage", "status", "sha256", "warnings") if k in result
        }
        row["materials"][key].update(
            coverage="unseen",
            note=UNREVIEWED,
            locations={ref: obs["at"] for ref, obs in result["observations"].items()},
        )
    if any(x["stage"] == "display" and x["kind"] in ("image", "video") for x in index.values()):
        row["scope"]["sensory"] = "missing"
    if any(x["stage"] == "content" and x["observations"] for x in index.values()):
        row["mode"] = "standard"
    for filename, doc in [("index.json", index), ("draft.json", row)]:
        (out / filename).write_text(
            json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
    return {
        key: dict(status=v["status"], observations=len(v["observations"]), warnings=v["warnings"])
        for key, v in index.items()
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("--out", type=Path, required=True, help="new output directory")
    args = p.parse_args()
    try:
        require(args.manifest.stat().st_size <= 2_000_000, "清单过大")
        data = loads(args.manifest.read_text(encoding="utf-8-sig"))
        result = collect(data, args.manifest.resolve().parent, args.out)
    except (ValueError, OSError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return int(any(r["status"] != "ready" for r in result.values()))


if __name__ == "__main__":
    sys.exit(main())
