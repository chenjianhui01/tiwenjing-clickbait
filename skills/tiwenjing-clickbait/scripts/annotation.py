"""Check a pre-content promise plan against a strict review, without assigning scores."""

from copy import deepcopy

from agent_views import project
from binding import validate_path, validate_refs_path
from review import flag, integer, obj, references, require, review, string

KINDS = (
    "content",
    "answer",
    "method",
    "evidence",
    "resource",
    "reward",
    "price",
    "trial",
    "renewal",
    "cancel",
    "refund",
    "reminder",
    "eligibility",
    "timing",
    "other",
)
ENDS = ("read", "watch", "obtain", "transact", "cancel", "refund", "other")
EVENTS = ("regular", "delay", "interaction", "redirect", "unknown")


def validate_details(plan):
    details = obj(plan.get("details", {}), name="details")
    seen = set()
    for k, d in details.items():
        obj(d, "role parent cue display test", name=k)
        require(d["role"] in ("condition", "fact"), k + " 仅允许 condition 或 fact")
        parent = d["parent"]
        if parent is not None or d["role"] == "condition":
            require(string(parent, k + ".parent") in plan["atoms"], k + " 上层承诺不存在")
        refs = references(d["display"], plan["display"], k + ".display")
        cue = string(d["cue"], k + ".cue")
        require(any(cue in plan["display"][ref] for ref in refs), k + " cue 未出现在展示")
        test = string(d["test"], k + ".test")
        identity = (parent, frozenset(refs), cue, test)
        require(identity not in seen, k + " 条件或事实重复")
        seen.add(identity)


def match_keys(actual, expected, message):
    """Name missing or unexpected IDs without echoing source content."""
    missing = sorted(expected.keys() - actual.keys())
    extra = sorted(actual.keys() - expected.keys())
    if missing:
        message += "，缺少 " + "、".join(missing)
    if extra:
        message += "，多出 " + "、".join(extra)
    require(not missing and not extra, message)


def check_findings(plan, record, findings):
    details = plan.get("details", {})
    match_keys(obj(findings, name="findings"), details, "findings 与 details 须逐项对应")
    for k, v in findings.items():
        obj(v, "state refs reason", name=k)
        state = v["state"]
        require(state in ("met", "conflict", "unknown"), k + " 核查状态无效")
        string(v["reason"], k + ".reason")
        d = details[k]
        parent = d["parent"]
        path = record["claims"][parent]["path"] if parent else record["binding"]["path"]
        validate_refs_path(d["display"], record["sources"], record["paths"], path, k)
        if state != "unknown" or v["refs"] != []:
            refs = references(v["refs"], record["sources"], k + ".refs")
            validate_refs_path(refs, record["sources"], record["paths"], path, k)
            require(
                all(record["sources"][t]["stage"] == "content" for t in refs),
                k + " 需要实际内容证据",
            )
        if d["role"] == "condition" and state != "met":
            claim = record["claims"][parent]
            count = claim.get("count")
            full = claim["f"] == 1 if not count else count["valid"] == count["total"]
            require(not full, k + " 条件未知或冲突，不能确认完全兑现")


def check_plan(plan):
    obj(plan, "id entry neutral display paths atoms", "no_claims_reason details", name="plan")
    for key in ("id", "entry", "neutral"):
        string(plan[key], "plan." + key)
    display = obj(plan["display"], name="display")
    paths = obj(plan["paths"], name="paths")
    require(display and paths, "请提供展示原文与消费路径")
    for key, quote in display.items():
        string(quote, "display." + key)
    for key, row in paths.items():
        obj(row, "end goal", name=key)
        require(row["end"] in ENDS, key + " 未知终点")
        string(row["goal"], key + ".goal")
    atoms = obj(plan["atoms"], name="atoms")
    require(bool(atoms) != ("no_claims_reason" in plan), "无承诺时才提供 no_claims_reason")
    if not atoms:
        string(plan["no_claims_reason"], "no_claims_reason")
    seen = set()
    claims = {}
    for k, a in atoms.items():
        obj(a, "kind cue test text importance basis display path", "why", name=k)
        require(a["kind"] in KINDS, k + " 未知承诺类型")
        refs = references(a["display"], display, k + ".display")
        cue = string(a["cue"], k + ".cue")
        require(any(cue in display[t] for t in refs), k + " cue 须逐字来自所引展示")
        string(a["test"], k + ".test")
        text = string(a["text"], k + ".text")
        validate_path(paths, a["path"], k + ".path")
        integer(a["importance"], 1, 3, k + ".importance")
        require(a["basis"] in ("explicit", "strong_implicit"), k + " 依据无效")
        if a["basis"] == "strong_implicit" or "why" in a:
            string(a.get("why"), k + ".why")
        identity = (a["path"], "".join(text.split()).casefold())
        require(identity not in seen, k + " 同一路径重复承诺")
        seen.add(identity)
        claims[k] = {name: v for name, v in a.items() if name not in ("kind", "cue", "test")}
    validate_details(plan)
    return claims


def check_routes(routes, record):
    paths = record["paths"]
    sources = record["sources"]
    match_keys(obj(routes, name="routes"), paths, "逐路径说明覆盖，不能漏项或新增路径")
    ratings = {r["path"]: r for r in record.get("path_consumption", [])}
    if record.get("consumption"):
        r = record["consumption"]
        ratings[r["path"]] = r
    for key, v in routes.items():
        obj(v, "coverage event refs reason", name=key)
        coverage, event = v["coverage"], v["event"]
        require(coverage in ("full", "partial", "none"), key + " 覆盖无效")
        require(event in EVENTS, key + " 过程类型无效")
        string(v["reason"], key + ".reason")
        rating = ratings.get(key)
        if coverage == "none":
            require(v["refs"] == [] and event == "unknown", key + " 未观察路径不能归因")
        else:
            refs = references(v["refs"], sources, key + ".refs")
            validate_refs_path(refs, sources, paths, key, "routes." + key)
            require(all(sources[t]["stage"] == "content" for t in refs), key + " 过程须引用内容")
            if rating:
                require(set(rating["refs"]) <= refs, key + " 过程记录缺少 D6 所引证据")
        require(
            (event == "unknown") == (rating is None), key + " 未核不填 D6，评级需对应可观察行为"
        )
        if rating:
            require((rating["level"] == 0) == (event == "regular"), key + " 合理展开对应 D6 0")
            require(coverage == "full" or rating["level"] > 0, key + " 局部观察不能填 D6 0")


def inherit_record(record, plan, claims):
    """Opt in to shared identity. Keep explicit conflicts for the ordinary validators."""
    r = deepcopy(record)
    r.setdefault("version", "0.4")
    for key in ("id", "entry", "neutral", "no_claims_reason"):
        if key in plan:
            r.setdefault(key, plan[key])
    binding = obj(r.get("binding"), name="binding")
    work = string(binding.get("work"), "binding.work")
    binding.setdefault("strict", True)
    binding.setdefault("entry", plan["entry"])
    paths = plan["paths"]
    for key, row in obj(r.get("paths"), name="paths").items():
        if key in paths:
            obj(row).setdefault("scope", paths[key]["goal"])
    for key, row in obj(r.get("claims"), name="claims").items():
        if key in claims:
            for field, value in claims[key].items():
                obj(row).setdefault(field, deepcopy(value))
    for key, row in obj(r.get("sources"), name="sources").items():
        obj(row).setdefault("work", work)
        row.setdefault("entry", plan["entry"])
        if row.get("stage") == "display" and key in plan["display"]:
            row.setdefault("quote", plan["display"][key])
    if len(paths) == 1:
        path = next(iter(paths))
        binding.setdefault("path", path)
        for source in r["sources"].values():
            source.setdefault("path", path)
        require(isinstance(r.get("readings"), list), "readings 应为数组")
        for reading in r["readings"]:
            obj(reading).setdefault("path", path)
    return r


def annotate(data):
    obj(data, "plan", "record routes findings inherit view", name="annotate")
    plan = data["plan"]
    claims = check_plan(plan)
    require(("record" in data) == ("routes" in data), "record 与 routes 须一起提供")
    if "record" not in data:
        require(data.keys() == {"plan"}, "事前计划只能提交 plan")
        return dict(id=plan["id"], plan=plan, claims=claims)
    r = obj(data["record"])
    if flag(data.get("inherit", False), "inherit"):
        r = inherit_record(r, plan, claims)
    require(
        r.get("version") == "0.4" and obj(r.get("binding")).get("strict") is True, "需要严格 0.4"
    )
    for field in ("id", "entry", "neutral", "no_claims_reason"):
        require(plan.get(field) == r.get(field), field + " 与冻结计划不一致")
    shown = {
        k: v.get("quote")
        for k, v in obj(r.get("sources")).items()
        if obj(v).get("stage") == "display"
    }
    require(shown == plan["display"], "展示原文或来源集合已变更")
    match_keys(obj(r.get("paths")), plan["paths"], "路径集合已变更")
    for k, v in plan["paths"].items():
        require(obj(r["paths"][k]).get("scope") == v["goal"], k + " 路径终点已变更")
    match_keys(obj(r.get("claims")), claims, "冻结承诺不能增删或合并")
    for k, c in claims.items():
        final = obj(r["claims"][k])
        fixed = {t: v for t, v in final.items() if t not in ("f", "evidence", "count")}
        require(fixed == c, k + " 承诺字段变化")
        if c["importance"] >= 2:
            require(k in obj(r.get("rechecks", {})), k + " 缺少反证复核")
    result = review(r)
    check_routes(data["routes"], r)
    check_findings(plan, r, data.get("findings", {}))
    view = data.get("view", "full")
    if view != "full":
        short = project(result, view)
        if view == "summary":
            limits = {
                k: v["reason"]
                for k, v in data["routes"].items()
                if v["event"] == "unknown" or v["coverage"] != "full"
            }
            if limits:
                short["route_limits"] = limits
        return dict(id=plan["id"], result=short)
    out = dict(id=plan["id"], plan=plan, routes=data["routes"], result=result)
    if "findings" in data:
        out["findings"] = data["findings"]
    return out
