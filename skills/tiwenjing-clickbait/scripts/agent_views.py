"""Optional host aids. Validate evidence links, never infer claims or change scores."""

from binding import path_compatible, validate_binding, validate_refs_path
from review import NEXT_VERSION, obj, references, require, string


def bind_draft(row, config):
    """Bind title/body supplied from one observation. No clock or sensory guesses."""
    obj(config, "entry scope observed_at", "work path origin", "bind")
    entry = string(config["entry"], "bind.entry")
    path = string(config.get("path", "main"), "bind.path")
    work = string(config.get("work", row["id"]), "bind.work")
    scope = string(config["scope"], "bind.scope")
    row.update(
        version=NEXT_VERSION,
        entry=entry,
        binding=dict(work=work, entry=entry, path=path, strict=True),
        paths={path: dict(label=entry, scope=scope)},
    )
    for source in row["sources"].values():
        source.update(
            work=work,
            entry=entry,
            path=path,
            observed_at=config["observed_at"],
            origin=config.get("origin", "page"),
        )
    for gap in row["scope"]["pending"]:
        gap["path"] = path
    validate_binding(row)
    return row


def issue_index(record):
    ids = {}
    for i, issue in record["issues"].items():
        for key in issue["claims"]:
            ids.setdefault(key, set()).add(i)
    for group in record.get("joint", {}).values():
        ids.setdefault(group["goal"], set()).update(group["remove"])
    return {key: sorted(items) for key, items in ids.items()}


def validate_rechecks(record, result):
    """Check host notes against an already validated 0.4 record, without rating them."""
    require(record["binding"].get("strict") is True, "rechecks 需要严格绑定")
    sources = record["sources"]
    missing = set(result["M"]["fulfillment"]["pending"])
    index = issue_index(record)
    for key, item in obj(record["rechecks"], name="rechecks").items():
        require(key in record["claims"], "复核承诺不存在 " + key)
        claim = record["claims"][key]
        obj(item, "finding refs reason", name="rechecks." + key)
        string(item["reason"], "复核说明")
        finding = item["finding"]
        require(finding in ("clear", "explained", "conflict", "open"), "未知复核状态")
        refs = references(item["refs"], sources, "rechecks." + key)
        validate_refs_path(refs, sources, record["paths"], claim["path"], "rechecks." + key)
        issues = index.get(key, [])
        if finding == "open":
            require(
                key in missing
                and any(
                    g["axis"] == "M"
                    and path_compatible(
                        record["paths"], g.get("path", record["binding"]["path"]), claim["path"]
                    )
                    for g in result["pending"]
                ),
                "未解决的承诺须保留兑现缺口和对应 M 待核",
            )
        elif finding == "conflict":
            require(
                issues and any(refs.intersection(record["issues"][i]["refs"]) for i in issues),
                "确认反证须引用该承诺的已确认偏差证据",
            )
        else:
            require(key not in missing and not issues, "有待核或偏差的承诺不能标为已排除")
            require(bool(refs.intersection(claim.get("evidence", []))), "须引用该承诺的交付证据")
            count = claim.get("count")
            full = count["valid"] == count["total"] if count else claim["f"] == 1
            require(full, "未完全兑现不能标为已排除")


def audit_claims(result):
    """Pointers for a second pass, including sources already used for fulfillment."""
    r = result["evidence"]
    index = issue_index(r)
    missing = set(result["M"]["fulfillment"]["pending"])
    for key, c in r["claims"].items():
        if c["importance"] < 2:
            continue
        row = dict(
            importance=c["importance"],
            display=c["display"],
            evidence=c.get("evidence", []),
            issues=index.get(key, []),
            finding=r.get("rechecks", {}).get(key, {}).get("finding"),
            pending=key in missing,
            checked_refs=r.get("rechecks", {}).get(key, {}).get("refs", []),
        )
        if "binding" in result:
            row["path"] = c["path"]
        yield key, row


VIEWS = ("full", "compact", "audit", "reader", "creator", "summary", "triage")


def route(data):
    """A nullable category cannot distinguish an open subtype from an open decision."""
    label = data["category"]
    if data["clickbait"] is None:
        label = "总判待核 · " + data["status"]
    elif label is None:
        detail = "过度诱导成立，实质误导待核" if data["I"] else "实质误导成立，过度诱导待核"
        label = "标题党成立，分型待核 · " + detail
    if data["grade"] == 2:
        label += " · 已确认中等偏差 M2"
    data["label"] = label


def summarize(result, data):
    """Keep the host's answer and locators, never infer a correction or a cause."""
    r = result["evidence"]
    data.update(answer=result["answer"], pending=result["pending"])
    data["locations"] = {k: v["at"] for k, v in r["sources"].items()}
    data["claim_refs"] = {k: c.get("evidence", []) for k, c in r["claims"].items()}
    if len(r.get("paths", {})) > 1:
        data["source_paths"] = {k: v["path"] for k, v in r["sources"].items()}
    if r["issues"]:
        data["issues"] = {
            k: {t: v[t] for t in ("refs", "reason", "correction", "absence_check") if t in v}
            for k, v in r["issues"].items()
        }
    counts = {k: c["count"] for k, c in r["claims"].items() if "count" in c}
    if counts:
        data["counts"] = counts
    if data["I"] is True:
        # These are revision leads grouped by reading, not automatic rewrites.
        data["edit_targets"] = [
            {k: signal for k, signal in reading["signals"].items() if graded["levels"][k] >= 2}
            for reading, graded in zip(r["readings"], result["I"]["readings"])
        ]
    if result["D6"]:
        data["process"] = result["D6"]


def explain(result, data):
    """Keep evidence pointers and host reasons. Do not copy raw sources or generate edits."""
    r = result["evidence"]
    creator = data["view"] == "creator"
    if creator:
        data["neutral"] = r["neutral"]
    data.update(
        answer=result["answer"],
        pending=result["pending"],
        scores={k: result[k]["score"] for k in ("I", "M")},
        locations={
            k: {key: s[key] for key in ("at", "stage", "path", "origin") if key in s}
            for k, s in r["sources"].items()
        },
        checks={
            k: {field: c[field] for field in ("display", "evidence", "count", "path") if field in c}
            for k, c in r["claims"].items()
        },
        issues={
            k: {field: value for field, value in issue.items() if creator or field != "correction"}
            for k, issue in r["issues"].items()
        },
        readings=[
            dict(levels=graded["levels"], **reading)
            for reading, graded in zip(r["readings"], result["I"]["readings"])
        ],
    )
    if result["D6"]:
        data["process"] = result["D6"]
    for key in ("rechecks", "path_consumption", "joint", "av_checks"):
        if r.get(key):
            data[key] = r[key]


def project(result, view):
    require(view in VIEWS, "view 应为 " + "、".join(VIEWS))
    if view == "full":
        return result
    # The shared compact base has no source bodies, answers or host explanations.
    data = {
        k: result[k]
        for k in (
            "id",
            "version",
            "entry",
            "mode",
            "status",
            "complete",
            "clickbait",
            "category",
            "CBI",
            "CBI_bounds",
        )
    }
    data.update(
        view=view,
        I=result["I"]["verdict"],
        M=result["M"]["verdict"],
        grade=result["M"]["confirmed_grade"],
        pending=[{k: v for k, v in gap.items() if k != "reason"} for gap in result["pending"]],
        D6=result["D6"]["level"] if result["D6"] else None,
    )
    if "binding" in result:
        binding = result["binding"]
        data.update(
            work=binding["work"],
            path=binding["path"],
            scope=result["paths"][binding["path"]]["scope"],
        )
        if result["D6"]:
            data["D6_path"] = result["D6"]["path"]
    if "D6_by_path" in result:
        data["D6_by_path"] = {p: v["level"] for p, v in result["D6_by_path"].items()}
    if result.get("av_checks"):
        data["av_states"] = {k: v["state"] for k, v in result["av_checks"].items()}
    if result.get("verification"):
        data["has_verification"] = True
    r = result["evidence"]
    missing = set(result["M"]["fulfillment"]["pending"])
    data["recheck_due"] = [
        k
        for k, c in r["claims"].items()
        if c["importance"] >= 2 and (k in missing or k not in r.get("rechecks", {}))
    ]
    if view in ("summary", "triage"):
        route(data)
    if view == "summary":
        summarize(result, data)
    if view in ("reader", "creator"):
        explain(result, data)
    if view == "audit":
        data["claims"] = dict(audit_claims(result))
        data["readings"] = [
            dict(index=i, paths=item["paths"], levels=item["levels"])
            for i, item in enumerate(result["I"]["readings"], 1)
        ]
        data["sources"] = {
            k: dict(
                stage=s["stage"],
                path=s.get("path"),
                correction_reachable=s.get("correction", {}).get("reachable"),
            )
            for k, s in r["sources"].items()
        }
    return data
