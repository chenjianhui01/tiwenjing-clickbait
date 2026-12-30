"""Validate one host review and derive a reproducible, scoped decision."""

from fractions import Fraction

from induction import ANCHORS, classify, score

VERSION = "0.3"
LEGACY_VERSION = "0.2"
NEXT_VERSION = "0.4"
RELEASE = "0.4.0"
MATRIX = ((0, 0, 0), (5, 10, 15), (15, 30, 45), (30, 50, 70), (40, 65, 85))
BANDS = ((0, 0), (1, 29), (30, 59), (60, 100))
LABELS = {
    (False, False): "未构成标题党",
    (True, False): "诱导型",
    (False, True): "误导型",
    (True, True): "复合型",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def string(value, name):
    require(isinstance(value, str) and value.strip(), name + " 应为非空字符串")
    return value


def obj(value, keys=None, optional="", name="record"):
    require(isinstance(value, dict), name + " 应为对象")
    for key in value:
        string(key, name + " key")
    if keys is not None:
        missing = set(keys.split()) - value.keys()
        extra = value.keys() - set((keys + " " + optional).split())
        require(not missing, name + " 缺少 " + ",".join(sorted(missing)))
        require(not extra, name + " 未知字段 " + ",".join(sorted(extra)))
    return value


def integer(value, low, high, name):
    require(type(value) is int and low <= value <= high, f"{name} 应是 {low}～{high} 的整数")
    return value


def flag(value, name):
    require(type(value) is bool, name + " 应为布尔值")
    return value


def references(ids, pool, name):
    require(isinstance(ids, list) and ids, name + " 至少需要一项")
    for key in ids:
        require(string(key, name) in pool, name + " 引用不存在 " + key)
    require(len(ids) == len(set(ids)), name + " 引用重复")
    return set(ids)


def evidence(ids, sources, stages, name):
    ids = references(ids, sources, name)
    require(any(sources[k]["stage"] in stages for k in ids), name + " 缺少相应阶段的证据")
    return ids


def removal_test(removals, candidates):
    obj(removals, name="remove")
    require(
        len(removals) >= 2 and removals.keys() <= candidates, "组合至少需要两个合格且独立的成员"
    )
    for k, note in removals.items():
        string(note, "remove." + k)


def validate_decisive(proof, sources, paths, path, complete):
    """Validate a host's exceptional IM01 conclusion without changing intensity."""
    require(complete, "单项缺口需要完整展示")
    obj(proof, "kind control", "evidence", "decisive")
    string(proof["control"], "补全必要条件的对照")
    kind = proof["kind"]
    require(kind in ("gate", "hook"), "未知缺口类型")
    if kind == "hook":
        require("evidence" not in proof, "hook 只核展示")
        return
    refs = references(proof.get("evidence"), sources, "gate.evidence")
    require(all(sources[key]["stage"] == "content" for key in refs), "重大条件须引内容证据")
    if paths is not None:
        from binding import validate_refs_path

        validate_refs_path(refs, sources, paths, path, "gate.evidence")


def reading(data, sources, sensory, paths=None, *, complete=False):
    bound = paths is not None
    obj(data, "signals", "separation combination" + (" path" if bound else ""), "reading")
    path = None
    if bound:
        from binding import validate_path

        path = validate_path(paths, data.get("path"), "reading.path")
    levels, standalone = {}, []
    decisive = False
    for key, signal in obj(data["signals"], name="signals").items():
        require(key in ANCHORS, "未知机制 " + key)
        require(sensory or key != "IM09", "感官不适用时不能填 IM09")
        obj(signal, "anchor refs reason", "standalone decisive", key)
        anchor = string(signal["anchor"], "anchor")
        require(anchor in ANCHORS[key], key + " 无此锚点 " + anchor)
        refs = evidence(signal["refs"], sources, {"display"}, key)
        if bound:
            from binding import validate_refs_path

            validate_refs_path(refs, sources, paths, path, key)
        string(signal["reason"], key + ".reason")
        levels[key] = ANCHORS[key][anchor]
        if "decisive" in signal:
            require(key == "IM01" and anchor == "hide_key", "仅 IM01 hide_key 可单独证明 D")
            require(all(sources[r]["stage"] == "display" for r in refs), "缺口须引用展示原文")
            validate_decisive(signal["decisive"], sources, paths, path, complete)
            decisive = True
        if levels[key] == 4:
            if flag(signal.get("standalone"), key + ".standalone"):
                standalone.append(key)
        else:
            require("standalone" not in signal, "仅 4 级需要 standalone")
    members = {k for k, n in levels.items() if n >= 2}
    combined = False
    if len(members) >= 2:
        string(data.get("separation"), "separation")
        group = obj(data.get("combination"), "impact reason", "remove control", "combination")
        string(group["reason"], "combination.reason")
        impact = group["impact"]
        if impact != "none":
            require(impact in ("IA1", "IA2", "IA3", "IA4"), "无效组合影响")
            removal_test(group.get("remove"), members)
            used = set(group["remove"])
            if impact == "IA1":
                require("IM01" in used, "IA1 需要信息缺口")
            if impact == "IA2":
                require(
                    len(used & {"IM04", "IM05", "IM06", "IM07", "IM08"}) >= 2,
                    "IA2 需要两种独立压力",
                )
            if impact == "IA4":
                require("IM09" in used, "IA4 需要感官刺激")
            if impact in ("IA3", "IA4"):
                string(group.get("control"), "combination.control")
            combined = True
        else:
            require("remove" not in group and "control" not in group, "无组合时不填组合证明")
    else:
        require("combination" not in data, "不足两个独立中等机制")
    paths = classify(levels, standalone, combined)
    if decisive:
        paths.append("D")
    return dict(levels=levels, paths=paths, **score(levels, sensory, combined))


def induction(record):
    scope = record["scope"]
    sensory = scope["sensory"]
    require(sensory in ("na", "checked", "missing"), "sensory 取 na/checked/missing")
    complete = scope["display_complete"]
    require(not complete or sensory != "missing", "缺失感官材料不能标为展示完整")
    readings = record["readings"]
    require(isinstance(readings, list) and readings, "readings 需要至少一种解释")
    paths = record.get("paths") if record.get("version") == NEXT_VERSION else None
    results = [
        reading(row, record["sources"], sensory != "na", paths, complete=complete)
        for row in readings
    ]
    codes = {bool(r["paths"]) for r in results}
    # Each supplied positive reading must survive any unresolved context.
    verdict = True if codes == {True} else False if complete and codes == {False} else None
    values = [r["score"] for r in results]
    if not complete:
        for r in results:
            # A partial scan only supplies contributions to the lower bound.
            r["d1"] = [n or None for n in r["d1"]]
            for field in ("score", "base"):
                r[field + "_lower_bound"] = r.pop(field)
    low, high = min(values), max(values) if complete else 100
    return dict(
        verdict=verdict,
        score=low if complete and low == high else None,
        bounds=[low, high],
        readings=results,
    )


def fulfillment(claims, sources, *, strict=False, paths=None):
    total = checked = earned = 0
    core = core_done = 0
    needs_review, partial, failed_core = set(), set(), set()
    seen = set()
    bound = paths is not None
    for key, claim in claims.items():
        obj(
            claim,
            "text importance display basis f" + (" path" if bound else ""),
            "evidence why count",
            key,
        )
        path = None
        if bound:
            from binding import validate_path

            path = validate_path(paths, claim.get("path"), key + ".path")
        string(claim["text"], key + ".text")
        a = integer(claim["importance"], 1, 3, key + ".importance")
        require(claim["basis"] in ("explicit", "strong_implicit"), "只能纳入明示或强隐含承诺")
        if claim["basis"] == "strong_implicit":
            string(claim.get("why"), key + ".why")
        display = evidence(claim["display"], sources, {"display"}, key + ".display")
        if bound:
            from binding import validate_refs_path

            validate_refs_path(display, sources, paths, path, key + ".display")
        if strict:
            require(
                all(sources[k]["stage"] == "display" for k in display),
                key + ".display 只能引用点击前证据",
            )
            signature = (claim["text"].strip(), frozenset(display))
            require(signature not in seen, "同一展示证据上的相同承诺须合并")
            seen.add(signature)
        total += a
        core += a == 3
        f = claim["f"]
        known = 1
        if "count" in claim:
            require(f is None, "count 由工具推导，f 必须为 null")
            counts = obj(claim["count"], "total valid unknown", name="count")
            n = integer(counts["total"], 1, 10**9, "total")
            valid = integer(counts["valid"], 0, n, "valid")
            unknown = integer(counts["unknown"], 0, n - valid, "unknown")
            known, f = Fraction(n - unknown, n), Fraction(valid, n)
        elif f is None:
            known, f = 0, 0
        else:
            require(type(f) in (float, int) and 0 <= f <= 1, key + ".f 应为 0～1 或 null")
        f = Fraction(str(f))
        if known == 1 and not f and a == 3:
            failed_core.add(key)
        if known or "evidence" in claim:
            refs = evidence(claim.get("evidence"), sources, {"content"}, key + ".evidence")
            if bound:
                from binding import validate_refs_path

                validate_refs_path(refs, sources, paths, path, key + ".evidence")
            if strict:
                require(
                    all(sources[k]["stage"] == "content" for k in refs),
                    key + ".evidence 只能引用作品实际交付",
                )
        if known < 1:
            needs_review.add(key)
        elif a == 3:
            core_done += 1
        if f < known:
            partial.add(key)
        checked += known * a
        earned += f * a

    def percent(value, denom):
        return round(float(100 * value / denom), 4) if denom else None

    result = dict(
        checked_percent=percent(earned, checked),
        coverage=percent(checked, total),
        core_checked=core_done,
        core_total=core,
        pending=sorted(needs_review),
        bounds=[percent(earned, total), percent(earned + (total - checked), total)]
        if total
        else None,
    )
    # Use exact ratios at boundaries. Never award an overall grade on an
    # incomplete denominator. Core overrides are applied after adjudication.
    base = None
    if total and total == checked:
        base = sum(100 * earned < limit * total for limit in (95, 80, 60, 30))
        if core and len(failed_core) == core:
            base = 4
    return result, partial, base


def validate_absence(record, data, keys, refs):
    """Only the specified promise has been exhaustively checked. Never close global coverage."""
    require(
        record["version"] == NEXT_VERSION and record["binding"].get("strict") is True,
        "专项缺项核查需要严格 0.4 绑定",
    )
    require(
        data["kind"] == "missing" and not record["scope"]["content_complete"],
        "专项核查只用于整体未完成的 missing",
    )
    require(record["mode"] != "quick", "专项缺项需正文核查")
    check = obj(data["absence_check"], "claim scope complete", name="absence_check")
    key = string(check["claim"], "absence_check.claim")
    require(keys == {key}, "专项核查须仅绑定当前偏差的一个承诺")
    string(check["scope"], "absence_check.scope")
    require(check["complete"] is True, "专项核查范围必须已查完整")
    claim = record["claims"][key]
    require(claim["f"] == 0 and "count" not in claim, "专项缺项要求该项确认未兑现，清单沿用 count")
    require(
        any(
            other != key and c["f"] is None and ("count" not in c or c["count"]["unknown"] > 0)
            for other, c in record["claims"].items()
        ),
        "专项缺项须与另一承诺的兑现缺口分开",
    )
    note = obj(obj(record.get("rechecks", {})).get(key), name="专项缺项的复核记录")
    require(note.get("finding") == "conflict", "专项缺项须有确认偏差的反证复核")
    sources = record["sources"]
    checked = references(note.get("refs"), sources, "专项核查复核引用")
    require(
        refs <= checked and refs <= set(claim["evidence"]), "专项缺项须由同一组交付与复核证据支持"
    )
    for ref in refs:
        source = sources[ref]
        require(
            source["stage"] == "content" and source["path"] == claim["path"],
            "专项缺项只接受该承诺同路径正文证据",
        )
        if "observation" in source:
            asset = record["materials"][source["observation"]["asset"]]
            require(asset["coverage"] == "reviewed", "局部采样不能证明专项缺项")


def problem(data, claims, sources, complete, checks, paths, record):
    obj(
        data,
        "claims refs kind deviation impact reason correction",
        "core_effect absence_check",
        "issue",
    )
    keys = references(data["claims"], claims, "issue.claims")
    a = max(claims[k]["importance"] for k in keys)
    kind = data["kind"]
    require(kind in ("conflict", "missing", "entry", "citation"), "非法偏差类型")
    stage = {"entry": "display", "citation": "external"}.get(kind, "content")
    refs = evidence(data["refs"], sources, {stage}, "issue.refs")
    if paths is not None:
        from binding import validate_refs_path

        claim_paths = {claims[k]["path"] for k in keys}
        require(len(claim_paths) == 1, "同一偏差只能引用同一路径的承诺")
        validate_refs_path(refs, sources, paths, next(iter(claim_paths)), "issue.refs")
    if kind == "citation":
        require(
            any(
                k in checks
                and checks[k]["promise"]
                and checks[k]["external"] == "refute"
                and refs.intersection(checks[k]["original"])
                for k in keys
            ),
            "引用失真须为发布时可核实、同范围的来源反证",
        )
        require(
            any(sources[k]["stage"] == "content" for k in refs),
            "引用失真还须定位作品实际引用的依据",
        )
    if kind == "entry":
        left = {s for k in keys for s in claims[k]["display"]}
        require(
            any(k not in left and sources[k]["stage"] == "display" for k in refs),
            "入口内部冲突需要另一处展示证据",
        )
    if "absence_check" in data:
        validate_absence(record, data, keys, refs)
    elif kind == "missing":
        require(complete, "材料不完整不能断言未提供，严格 0.4 有独立完整核查时可用 absence_check")
    b = integer(data["deviation"], 1, 4, "deviation")
    impact = obj(data["impact"], name="impact")
    require(impact and set(impact) <= {f"J{i}" for i in range(1, 8)}, "impact 需要 J1～J7")
    grade = max(1, max(integer(v, 0, 3, "impact") for v in impact.values()))
    for field in ("reason", "correction"):
        string(data[field], field)
    if grade == 3:
        require(a >= 2, "次要项不能单独触发 M3，复核核心性或共同影响")
        require(
            any(claims[k]["basis"] == "explicit" and claims[k]["importance"] >= 2 for k in keys)
            or a == 3,
            "隐含承诺独立触发 M3 需要核心级别",
        )
        string(data.get("core_effect"), "core_effect")
    low, high = BANDS[grade]
    value = min(high, max(low, MATRIX[b][a - 1]))
    return dict(grade=grade, score=value)


def fuse(items):
    """Only the highest impact band can increase the aggregate within that band."""
    grade = max((item["grade"] for item in items), default=0)
    values = sorted((item["score"] for item in items if item["grade"] == grade), reverse=True)
    first, second, third = (values + [0] * 3)[:3]
    ceiling = BANDS[grade][1]
    return grade, round(first + (ceiling - first) * (0.4 * second / 100 + 0.2 * third / 100), 4)


def misleading(record, checks):
    scope, claims = record["scope"], obj(record["claims"], name="claims")
    sources, issues = record["sources"], obj(record["issues"], name="issues")
    paths = record.get("paths") if record.get("version") == NEXT_VERSION else None
    coverage, partial, d4 = fulfillment(
        claims, sources, strict=record["version"] in (VERSION, NEXT_VERSION), paths=paths
    )
    items, accounted = {}, set()
    for key, data in issues.items():
        items[key] = problem(
            data, claims, sources, scope["content_complete"], checks, paths, record
        )
        accounted.update(data["claims"])
        if items[key]["grade"] == 3 and d4 is not None:
            if any(claims[k]["importance"] == 3 and k in partial for k in data["claims"]):
                d4 = max(3, d4)
    groups = obj(record.get("joint", {}), name="joint")
    eligible = {k for k, v in items.items() if v["grade"] < 3}
    for key, group in groups.items():
        require(key not in items, "组合 ID 不能重复")
        obj(group, "remove goal core_effect deviation", name="joint")
        removal_test(group["remove"], eligible)
        string(group["core_effect"], "joint.core_effect")
        goal = string(group["goal"], "goal")
        require(goal in claims and claims[goal]["importance"] == 3, "组合需要明确核心目标")
        if paths is not None:
            goal_path = claims[goal]["path"]
            for member in group["remove"]:
                member_paths = {claims[k]["path"] for k in issues[member]["claims"]}
                require(len(member_paths) == 1, "组合成员只能引用同一路径的承诺")
                require(next(iter(member_paths)) == goal_path, "组合不能跨路径汇总")
        b = integer(group["deviation"], 1, 4, "joint.deviation")
        for member in group["remove"]:
            items[member]["absorbed_by"] = key
            eligible.remove(member)
        accounted.add(goal)
        if d4 is not None and goal in partial:
            d4 = max(3, d4)
        items[key] = dict(grade=3, score=max(60, MATRIX[b][2]))

    active = [v for v in items.values() if "absorbed_by" not in v]
    grade, value = fuse(active)
    closed = (
        scope["content_complete"]
        and scope["display_complete"]
        and not any(item["axis"] == "M" for item in scope["pending"])
    )
    duplicates = set()
    for issue in issues.values():
        signature = (
            frozenset(issue["claims"]),
            frozenset(issue["refs"]),
            issue["kind"],
            issue["correction"],
        )
        require(signature not in duplicates, "相同承诺、证据和修复的重复问题须归并")
        duplicates.add(signature)
    if closed:
        require(not coverage["pending"], "未核承诺必须列为 pending")
        require(not partial - accounted, "部分或未兑现的承诺须说明偏差或保持待核")
        if not claims:
            string(record.get("no_claims_reason"), "no_claims_reason")
    coverage["d4"] = d4 if closed else None
    verdict = True if grade == 3 else False if closed else None
    return dict(
        verdict=verdict,
        score=value if closed else None,
        bounds=[value, value if closed else 92.65],
        confirmed_grade=grade if closed or grade else None,
        issues=items,
        fulfillment=coverage,
    )


def review(record):
    obj(record)
    version = record.get("version")
    extended = version in (VERSION, NEXT_VERSION)
    bound = version == NEXT_VERSION
    optional = "joint no_claims_reason consumption notes"
    if extended:
        optional += " materials verification"
    required = "version id entry mode scope sources neutral answer readings claims issues"
    if bound:
        required += " binding paths"
        optional += " av_checks path_consumption rechecks"
    obj(
        record,
        required,
        optional,
        "record",
    )
    require(version in (VERSION, LEGACY_VERSION, NEXT_VERSION), "未知版本，应为 0.2、0.3 或 0.4")
    for field in ("id", "entry", "neutral", "answer"):
        string(record[field], field)
    sources = obj(record["sources"], name="sources")
    for key, source in sources.items():
        if bound:
            obj(
                source,
                "stage at quote origin observed_at path",
                "event_at correction observation window work entry",
                name="sources." + key,
            )
        else:
            obj(source, "stage at quote", "observation" if extended else "", name="sources." + key)
        require(source["stage"] in ("display", "content", "external"), "非法证据阶段")
        string(source["at"], "at")
        string(source["quote"], "quote")
    paths = None
    if bound:
        from binding import validate_binding

        paths = validate_binding(record)
    stages = {s["stage"] for s in sources.values()}
    require("display" in stages, "缺少展示信息")
    scope = obj(record["scope"], "display_complete content_complete sensory pending", name="scope")
    shown = flag(scope["display_complete"], "display_complete")
    full = flag(scope["content_complete"], "content_complete")
    mode = record["mode"]
    require(mode in ("quick", "standard", "deep"), "mode 取 quick/standard/deep")
    require(not full or ("content" in stages and mode != "quick"), "完整核查需要正文及标准以上模式")
    require(
        ("external" in stages) == (mode == "deep"), "deep 要求实际外部来源，其他模式只用内部证据"
    )
    require(isinstance(scope["pending"], list), "pending 应为数组")
    pending = set()
    for item in scope["pending"]:
        obj(item, "axis state reason", "path" if bound else "", name="pending")
        require(item["axis"] in ("I", "M"), "axis 取 I/M")
        require(item["state"] in ("missing", "suspected", "disputed"), "无效 pending.state")
        string(item["reason"], "pending.reason")
        if bound and "path" in item:
            from binding import validate_path

            validate_path(paths, item["path"], "pending.path")
        pending.add(item["axis"])
    require(shown or pending == {"I", "M"}, "展示不完整须注明两轴缺口")
    require(full or "M" in pending, "内容不完整须注明 M 缺口")
    if extended:
        from provenance import validate_materials

        validate_materials(record)
    if record.get("consumption") is not None:
        e = obj(
            record["consumption"],
            "level refs reason" + (" path" if bound else ""),
            name="consumption",
        )
        integer(e["level"], 0, 4, "D6")
        refs = evidence(e["refs"], sources, {"content"}, "D6")
        if bound:
            from binding import validate_path, validate_refs_path

            path = validate_path(paths, e["path"], "D6.path")
            validate_refs_path(refs, sources, paths, path, "D6")
        string(e["reason"], "D6.reason")
    verification = None
    if extended:
        from verification import verify

        obj(record["claims"], name="claims")
        verification = verify(record)
    i, m = induction(record), misleading(record, verification["checks"] if verification else {})
    if len(record["readings"]) > 1:
        # All mutually exclusive readings were supplied. A disagreement on
        # the grade need not change the decision shared by every reading.
        require("I" in pending, "多种解释需要说明 I 分歧")
    elif "I" in pending:
        # An open gap has no exhaustive alternative. Only stable positive
        # evidence can survive it and the severity is at most a lower bound.
        if i["verdict"] is not True:
            i["verdict"] = None
        i["score"] = None
        i["bounds"][1] = 100
    axes = (i["verdict"], m["verdict"])
    verdict = True if True in axes else None if None in axes else False
    if i["verdict"] is None:
        require("I" in pending, "诱导解释有争议，需要标记待核项")
    cbi = [max(x, y) for x, y in zip(i["bounds"], m["bounds"])]
    unresolved = {p["state"] for p in scope["pending"]}
    status = (
        "已确认"
        if verdict is not None
        else "存在争议"
        if "disputed" in unresolved
        else "疑似"
        if "suspected" in unresolved
        else "证据不足"
    )
    certain_scores = all(
        axis["score"] is not None and axis["verdict"] is not None for axis in (i, m)
    )
    result = dict(
        version=record["version"],
        id=record["id"],
        entry=record["entry"],
        mode=mode,
        answer=record["answer"],
        clickbait=verdict,
        category=LABELS.get(axes),
        status=status,
        complete=shown and full and not scope["pending"],
        I=i,
        M=m,
        D6=record.get("consumption"),
        CBI=max(i["score"], m["score"]) if certain_scores else None,
        CBI_bounds=cbi,
        pending=scope["pending"],
        evidence=record,
    )
    if extended:
        result["verification"] = verification
    if bound:
        result["binding"] = record["binding"]
        result["paths"] = record["paths"]
        from binding import audit_scope

        result.update(audit_scope(record))
        if "rechecks" in record:
            from agent_views import validate_rechecks

            validate_rechecks(record, result)
    return result
