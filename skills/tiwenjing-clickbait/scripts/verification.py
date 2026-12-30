"""Claim-scoped external evidence and forecasts. No network or background activity."""

from datetime import datetime, timezone
from urllib.parse import urlsplit

from review import evidence, flag, integer, obj, require, string

DIRECTIONS = ("support", "refute", "limited", "irrelevant")


def moment(value, name):
    value = string(value, name)
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except ValueError as exc:
        raise ValueError(name + " 需要合法的 ISO 时间") from exc
    require(parsed.tzinfo is not None, name + " 需要时区")
    try:
        return parsed.astimezone(timezone.utc)
    except OverflowError as exc:
        raise ValueError(name + " 时间超出范围") from exc


def validate_origins(origins, external, as_of):
    require(origins.keys() == external, "origins 必须逐条对应 external 来源")
    urls = {}
    for key, source in origins.items():
        obj(
            source,
            "url publisher source_type layer root retrieved published",
            "quality upstream",
            key,
        )
        url = urlsplit(string(source["url"], "url"))
        require(
            url.scheme in ("https", "http")
            and url.hostname
            and url.username is None
            and url.password is None
            and not any(c.isspace() for c in source["url"]),
            "外部来源须给出已脱敏的公开 http(s) URL",
        )
        string(source["publisher"], "publisher")
        require(
            source["source_type"] in [f"S{i:02}" for i in range(1, 11)], "source_type 应为 S01～S10"
        )
        require(source["layer"] in [f"L{i}" for i in range(6)], "layer 应为 L0～L5")
        if source["layer"] == "L5":
            require(source["root"] is None, "无法溯源的材料不能算作独立证据组")
        if "upstream" in source or source["layer"] in ("L3", "L4") and source["root"] is not None:
            string(source.get("upstream"), "upstream")
        if source["root"] is not None:
            root = string(source["root"], "root")
            identity = (url.hostname.lower(), url.path.rstrip("/"), url.query)
            require(urls.setdefault(identity, root) == root, "相同来源 URL 不能归到两个独立组")
        retrieved = moment(source["retrieved"], "retrieved")
        require(retrieved <= as_of, "取证时间晚于核查时点")
        if source["published"] is not None:
            require(moment(source["published"], "published") <= retrieved, "来源发布晚于取证时间")
        if "quality" in source:
            # Optional profile, always reported separately from the classification.
            profile = source["quality"]
            require(isinstance(profile, list) and len(profile) == 6, "quality 应为六个来源指标")
            for value in profile:
                if value is not None and value != "N/A":
                    integer(value, 0, 4, "quality")
            require(profile[-1] is None, "历史可靠性暂未校准，不参与计算")


def quality(source):
    if "quality" not in source:
        return None
    applicable = [(v, w) for v, w in zip(source["quality"], [15, 25, 15, 20, 15, 10]) if v != "N/A"]
    pairs = [(v, w) for v, w in applicable if v is not None]
    weight = sum(w for _, w in pairs)
    return dict(
        coverage=round(100 * weight / sum(w for _, w in applicable), 2),
        score=round(25 * sum(v * w for v, w in pairs) / weight, 2) if weight else None,
    )


def support_status(internal, external):
    """Conservative synthesis for the same assertion. Never enters either risk axis."""
    if internal == "N/A":
        return "N/A"
    if (
        external == "disputed"
        or external == "refute"
        and internal in ("A", "B")
        or external == "support"
        and internal == "X"
    ):
        return "U"
    if external == "refute":
        return "X"
    if external == "support":
        return "A"
    return internal


def check_claim(check, origins, published, complete):
    obj(check, "internal obligation links reason", "promise", name="check")
    string(check["reason"], "check.reason")
    require(check["internal"] in ("A", "B", "C", "D", "X", "U", "N/A"), "无效内部证据状态")
    require(check["internal"] != "D" or complete, "未查完不能断言缺乏依据")
    require(check["obligation"] in ("E0", "E1", "E2", "E3", "E4"), "无效证据义务")
    if "promise" in check:
        require(
            check["promise"] in [f"EC0{i}" for i in range(1, 9)]
            and check["obligation"] != "E0"
            and check["internal"] != "N/A",
            "无效证据承诺",
        )
    links = obj(check["links"], name="links")
    groups = set()
    decisions = set()
    later = set()
    later_refs = set()
    conclusive = set()
    original = set()
    limited = []
    for ref, link in links.items():
        require(ref in origins, "来源不存在 " + ref)
        source = origins[ref]
        obj(link, "direction same_scope sufficient reason", "quality", name="link")
        direction = link["direction"]
        require(direction in DIRECTIONS, "无效支持方向")
        string(link["reason"], "link.reason")
        same = flag(link["same_scope"], "same_scope")
        sufficient = flag(link["sufficient"], "sufficient")
        if "quality" in link:
            values = link["quality"]
            require(isinstance(values, list) and len(values) == 6, "证据评价需 Q1～Q6")
            for q in values:
                if q is not None and q != "N/A":
                    integer(q, 0, 4, "quality")
            if sufficient:
                require(0 not in values, "证据存在实质缺陷，不能标为充分")
        if direction == "irrelevant":
            continue
        # Later documents are never evidence that support was available at publication.
        at = source["published"]
        if (
            not same
            or not sufficient
            or not source["root"]
            or at is None
            or direction == "limited"
            or source["layer"] in ("L3", "L4", "L5")
        ):
            limited.append(ref)
            continue
        if moment(at, "published") > published:
            later.add(direction)
            later_refs.add(ref)
            continue
        groups.add(source["root"])
        decisions.add(direction)
        conclusive.add(ref)
        if source["layer"] in ("L0", "L1"):
            original.add(ref)
    state = (
        "disputed"
        if len(decisions) > 1
        else next(iter(decisions))
        if decisions
        else "limited"
        if limited
        else "unverified"
    )
    subsequent = "disputed" if len(later) > 1 else next(iter(later)) if later else "unverified"
    return dict(
        internal=check["internal"],
        obligation=check["obligation"],
        promise=check.get("promise"),
        external=state,
        original=sorted(original),
        support_status=support_status(check["internal"], state),
        later=subsequent,
        later_refs=sorted(later_refs),
        independent_groups=sorted(groups),
        conclusive=sorted(conclusive),
        limited=sorted(limited),
    )


def forecast(data, sources, origins, published, as_of, links):
    obj(
        data,
        "kind due condition criterion displayed original",
        "source resolution",
        name="forecast",
    )
    require(data["kind"] in [f"P0{i}" for i in range(1, 7)], "无效预测类型")
    due = moment(data["due"], "due")
    require(due > published, "预测截止应晚于作品发布")
    string(data["condition"], "condition")
    string(data["criterion"], "criterion")
    shown = integer(data["displayed"], 0, 4, "displayed")
    delta = None
    if data["original"] is None:
        require("source" not in data, "无原始依据等级时不填 source")
    else:
        ref = string(data.get("source"), "source")
        evidence([ref], sources, {"content", "external"}, "source")
        if ref in origins:
            at = origins[ref]["published"]
            require(at and moment(at, "published") <= published, "不能用未来材料反推发布时语气")
            require(
                ref in links and links[ref]["direction"] != "irrelevant", "原始语气来源须关联该预测"
            )
        delta = shown - integer(data["original"], 0, 4, "original")
    state = "not_due" if as_of < due else "due_unverified"
    if "resolution" in data:
        r = obj(data["resolution"], "outcome refs reason", name="resolution")
        require(as_of >= due, "预测未到期，不可填事后结果")
        require(
            r["outcome"] in ("met", "missed", "partial", "condition_unmet", "unknown"),
            "未知到期状态",
        )
        string(r["reason"], "resolution.reason")
        refs = evidence(r["refs"], sources, {"external"}, "resolution.refs")
        require(
            all(
                ref in origins
                and origins[ref]["published"]
                and moment(origins[ref]["published"], "published") > published
                for ref in refs
            ),
            "到期结果需要有日期的事后外部证据",
        )
        state = r["outcome"]
        if state != "unknown":
            direct = [
                origins[ref]
                for ref in refs
                if origins[ref]["root"] and origins[ref]["layer"] in ("L0", "L1", "L2")
            ]
            require(direct, "确认到期结果需可追溯的直接证据")
            if state in ("missed", "partial"):
                require(
                    any(moment(s["published"], "published") >= due for s in direct),
                    "未实现或部分实现需要到期时或之后的证据",
                )
    change = (
        None
        if delta is None
        else "none"
        if delta <= 0
        else "review"
        if delta == 1
        else "clear"
        if delta == 2
        else "severe"
    )
    return dict(delta=delta, amplification=change, outcome=state, due=data["due"])


def verify(row):
    info = row.get("verification")
    if info is None:
        require(row["mode"] != "deep", "0.3 deep 需要来源链和核查时间")
        return None
    obj(info, "published as_of origins checks", "forecasts", "verification")
    as_of = moment(info["as_of"], "as_of")
    external = {k for k, v in row["sources"].items() if v["stage"] == "external"}
    origins = obj(info["origins"], name="origins")
    claims = obj(info["checks"], name="checks")
    predictions = obj(info.get("forecasts", {}), name="forecasts")
    # Relative dates on a card cannot establish which evidence existed at publication.
    # A purely internal Standard check never compares dates or consults other sources.
    if info["published"] is None:
        require(
            row["mode"] == "standard"
            and any(v["stage"] == "content" for v in row["sources"].values())
            and claims
            and not (external or origins or predictions),
            "未知发布时间仅适用于有正文、无外部来源和预测的标准内部核查",
        )
        published = None
    else:
        published = moment(info["published"], "published")
        require(published <= as_of, "核查时点早于发布")
    validate_origins(origins, external, as_of)
    checks = {}
    used = set()
    for key, check in claims.items():
        require(key in row["claims"], "核查指向未知承诺")
        checks[key] = check_claim(check, origins, published, row["scope"]["content_complete"])
        used.update(check["links"])
    forecasts = {}
    for key, item in predictions.items():
        require(key in checks, "预测须关联已核查主张")
        forecasts[key] = forecast(
            item, row["sources"], origins, published, as_of, info["checks"][key]["links"]
        )
        used.update(item.get("resolution", {}).get("refs", []))
        if item.get("source") in origins:
            used.add(item["source"])
    require(external == used, "外部来源均需关联具体主张或预测")
    roots = {v["root"] for v in origins.values() if v["root"]}
    return dict(
        checks=checks,
        forecasts=forecasts,
        source_count=len(origins),
        original_groups=sorted(
            {v["root"] for v in origins.values() if v["root"] and v["layer"] in ("L0", "L1")}
        ),
        unchecked=sorted(row["claims"].keys() - checks.keys()),
        identified_roots=len(roots),
        untraced=sum(not v["root"] for v in origins.values()),
        quality={k: quality(v) for k, v in origins.items() if "quality" in v},
    )


def timeline(before, after):
    """A stateless diff of two records supplied by the caller. No polling or storage."""
    from review import review

    old, new = review(before), review(after)
    require((old["id"], old["entry"]) == (new["id"], new["entry"]), "只能对比同一作品、同一入口")
    require(before.get("binding") == after.get("binding"), "复核需同一作品、入口和路径")
    if "binding" in before:
        require(before["paths"] == after["paths"], "复核路径定义必须一致")
    for row in (before, after):
        require(row.get("verification"), "对照记录需提供核查时点")
    a, b = before["verification"], after["verification"]
    require(a["published"] is not None and b["published"] is not None, "跨时点复核须有发布时间")
    require(
        moment(a["published"], "published") == moment(b["published"], "published"),
        "不同发布时间不能按同一版本复核",
    )
    require(moment(a["as_of"], "before") < moment(b["as_of"], "after"), "复核应晚于原核查时间")

    def summary(result, info):
        return dict(
            as_of=info["as_of"],
            published=info["published"],
            category=result["category"],
            clickbait=result["clickbait"],
            CBI=result["CBI"],
            verification=result["verification"],
        )

    changed = {}
    for field in ("sources", "claims", "issues", "joint", "materials"):
        left, right = before.get(field, {}), after.get(field, {})
        changed[field] = sorted(
            k for k in left.keys() | right.keys() if left.get(k) != right.get(k)
        )
    for field in ("origins", "checks", "forecasts"):
        left, right = a.get(field, {}), b.get(field, {})
        changed[field] = sorted(
            k for k in left.keys() | right.keys() if left.get(k) != right.get(k)
        )
    return dict(
        id=old["id"],
        entry=old["entry"],
        before=summary(old, a),
        after=summary(new, b),
        changed=changed,
        changed_sections=sorted(
            k for k in before.keys() | after.keys() if before.get(k) != after.get(k)
        ),
        monitor_started=False,
    )
