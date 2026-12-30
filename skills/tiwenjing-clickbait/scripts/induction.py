"""I axis. The anchor table shipped with the skill is the sole vocabulary."""

import re
from pathlib import Path


def _anchors():
    table = Path(__file__).resolve().parents[1] / "references" / "anchors.md"
    rows = {}
    for line in table.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\| (IM0[1-9]) ", line)
        if match:
            names = re.findall(r"`([a-z_]+)`", line)
            if len(set(names)) != 4:
                raise RuntimeError("Invalid anchor row: " + line)
            rows[match[1]] = dict(zip(names, range(1, 5)))
    if len(rows) != 9:
        raise RuntimeError("Missing IM anchors")
    return rows


ANCHORS = _anchors()
WEIGHTS = (25, 20, 20, 25, 10)


def score(levels, sensory, combined):
    """One highest grade per D1 dimension. Floors never stack."""
    grades = [levels.get(code, 0) for code in sorted(ANCHORS)]
    dims = grades[:3] + [max(grades[3:8])]
    if sensory:
        dims.append(grades[-1])
    base = 25 * sum(w * s for w, s in zip(WEIGHTS, dims)) / sum(WEIGHTS[: len(dims)])
    medium, strong, extreme = (sum(n >= k for n in grades) for k in (2, 3, 4))
    floor = max(
        (0, 10, 30, 50, 70)[max(grades)],
        40 if medium >= 3 else 35 if medium == 2 else 0,
        75 if strong >= 3 else 60 if strong == 2 or combined else 0,
        95 if extreme >= 3 else 85 if extreme == 2 else 0,
    )
    return dict(d1=dims, base=round(base, 4), floor=floor, score=round(max(base, floor), 4))


def classify(levels, standalone, combined):
    paths = []
    if any(levels[k] == 4 for k in standalone):
        paths.append("A")
    if sum(n >= 3 for n in levels.values()) >= 2:
        paths.append("B")
    if combined:
        paths.append("C")
    return paths
