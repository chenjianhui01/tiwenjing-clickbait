"""Validate 0.4 evidence provenance, clocks, paths and scope bindings."""

from datetime import datetime, timezone

from review import evidence, flag, integer, obj, require, string

ORIGINS = ("page", "visual", "audio", "caption", "author", "third_party", "case_file")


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


def validate_path(paths, value, name):
    value = string(value, name)
    require(value in paths, name + " 引用不存在的路径 " + value)
    return value


def path_compatible(paths, container, source):
    """A parent path may use evidence from its descendants, never from siblings."""
    validate_path(paths, container, "container")
    validate_path(paths, source, "source")
    current = source
    seen = set()
    while True:
        if current == container:
            return True
        require(current not in seen, "paths 存在循环")
        seen.add(current)
        parent = paths[current].get("parent")
        if parent is None:
            return False
        current = validate_path(paths, parent, "paths." + current + ".parent")


def validate_refs_path(refs, sources, paths, container, name):
    for ref in refs:
        require(
            sources[ref].get("correction", {}).get("reachable", True), name + " 引用了不可达更正"
        )
        require(
            path_compatible(paths, container, sources[ref]["path"]),
            name + " 引用跨路径证据 " + ref,
        )


def validate_binding(record):
    binding = obj(record["binding"], "work entry path", "strict", name="binding")
    strict = flag(binding.get("strict", False), "binding.strict")
    if record.get("av_checks") or record.get("path_consumption"):
        require(strict, "音画比较和分路径 D6 需开启 binding.strict")
    string(binding["work"], "binding.work")
    string(binding["entry"], "binding.entry")
    require(binding["entry"] == record["entry"], "binding.entry 与 record.entry 不一致")
    paths = obj(record["paths"], name="paths")
    require(paths, "paths 至少需要一项")
    for key, item in paths.items():
        obj(item, "label scope", "parent", name="paths." + key)
        string(item["label"], "paths." + key + ".label")
        string(item["scope"], "paths." + key + ".scope")
        if "parent" in item and item["parent"] is not None:
            parent = string(item["parent"], "paths." + key + ".parent")
            require(parent in paths, "paths." + key + ".parent 引用不存在的路径")
            require(parent != key, "paths." + key + " 不能指向自身")
    for key in paths:
        seen = set()
        current = key
        while paths[current].get("parent") is not None:
            require(current not in seen, "paths 存在循环")
            seen.add(current)
            current = paths[current]["parent"]
    validate_path(paths, binding["path"], "binding.path")
    as_of = None
    verification = record.get("verification")
    if isinstance(verification, dict) and "as_of" in verification:
        as_of = moment(verification["as_of"], "verification.as_of")
    for key, source in record["sources"].items():
        require(
            source["origin"] in ORIGINS,
            "sources." + key + ".origin 无效",
        )
        for field in ("work", "entry"):
            if strict or field in source:
                require(source.get(field) == binding[field], "sources." + key + " 不匹配 " + field)
        if "window" in source:
            window = obj(source["window"], "media start_ms end_ms", name="window")
            string(window["media"], "window.media")
            start = integer(window["start_ms"], 0, 10**12, "start_ms")
            end = integer(window["end_ms"], 0, 10**12, "end_ms")
            require(start < end, "时间窗结束须晚于开始")
        observed = moment(source["observed_at"], "sources." + key + ".observed_at")
        if as_of is not None:
            require(observed <= as_of, "sources." + key + ".observed_at 晚于核查时点")
        validate_path(paths, source["path"], "sources." + key + ".path")
        if "event_at" in source and source["event_at"] is not None:
            string(source["event_at"], "sources." + key + ".event_at")
        if "correction" in source:
            correction = obj(
                source["correction"], "at reachable", name="sources." + key + ".correction"
            )
            if correction["at"] is not None:
                at = moment(correction["at"], "sources." + key + ".correction.at")
                require(at <= observed, "更正时间晚于观察时间")
            flag(correction["reachable"], "sources." + key + ".correction.reachable")
    return paths


def channel(sources, check, path, field, origins):
    ref = string(check[field], field)
    require(ref in sources, "音画引用不存在 " + ref)
    source = sources[ref]
    require(source["origin"] in origins, field + " 来源类型不符")
    require(source["stage"] == "content" and source["path"] == path, "音画证据须同一内容路径")
    require("window" in source, "音画证据缺少时间窗")
    return source


def review_av(record):
    """Compare actual synchronized channels. A correction is separately attributable."""
    sources = record["sources"]
    results = {}
    for key, check in obj(record.get("av_checks", {}), name="av_checks").items():
        obj(check, "path audio picture relation reason", "correction target depends_on", name=key)
        path = validate_path(record["paths"], check["path"], key)
        require(check["relation"] in ("aligned", "conflict"), "音画关系无效")
        string(check["reason"], "音画依据")

        audio = channel(sources, check, path, "audio", {"audio"})
        picture = channel(sources, check, path, "picture", {"visual", "caption"})
        a, b = audio["window"], picture["window"]
        require(a["media"] == b["media"], "音画来自不同媒体")
        left, right = max(a["start_ms"], b["start_ms"]), min(a["end_ms"], b["end_ms"])
        require(left < right, "音画时间窗没有交集")
        state = "aligned" if check["relation"] == "aligned" else "unresolved"
        require(("correction" in check) == ("target" in check), "更正和被更正项必须同时给出")
        if "correction" in check:
            require(state == "unresolved", "仅冲突可关联更正")
            target = check["target"]
            require(target in (check["audio"], check["picture"]), "更正目标不在当前比较中")
            require(target != check["correction"], "更正不能指向自身")
            fix = channel(sources, check, path, "correction", {"audio", "visual", "caption"})
            require("correction" in fix, "需注明更正时间和可达性")
            w = fix["window"]
            require(w["media"] == a["media"], "更正来自不同媒体")
            require(w["start_ms"] >= sources[target]["window"]["start_ms"], "更正早于被更正内容")
            state = "reachable" if fix["correction"]["reachable"] else "unreachable"
        for field in ("audio", "picture"):
            source = sources[check[field]]
            if "correction" in source:
                require(check.get("correction") == check[field], "音画中已标更正须显式关联")
        if "depends_on" in check:
            claim_id = string(check["depends_on"], "depends_on")
            require(claim_id in record["claims"], "音画关联承诺不存在")
            claim = record["claims"][claim_id]
            require(path_compatible(record["paths"], claim["path"], path), "音画关联承诺跨路径")
            if state in ("unresolved", "unreachable"):
                require(
                    claim["f"] is None and "count" not in claim,
                    "决定兑现的音画冲突尚未解决，应保留未知",
                )
            else:
                required = {check["audio"], check["picture"]}
                if state == "reachable":
                    required.add(check["correction"])
                require(required.issubset(claim.get("evidence", [])), "承诺未引用关联音画与更正")
        results[key] = dict(**check, state=state, overlap_ms=[left, right], media=a["media"])
    return results


def audit_scope(record):
    """Validate all consumers after ordinary schema checks. Never aggregate path scores."""
    paths = record["paths"]
    root = record["binding"]["path"]
    sources = record["sources"]

    def within(path):
        require(path_compatible(paths, root, path), "跨路径引用超出 binding.path 范围")

    for group in (
        sources.values(),
        record["readings"],
        record["claims"].values(),
        record["scope"]["pending"],
    ):
        for item in group:
            within(item.get("path", root))
    require(
        len({r["path"] for r in record["readings"]}) == 1,
        "多种诱导解释须指向同一路径，其他路径另建记录",
    )
    info = record.get("verification") or {}
    for key, check in info.get("checks", {}).items():
        refs = set(check["links"])
        forecast = info.get("forecasts", {}).get(key, {})
        if "source" in forecast:
            refs.add(forecast["source"])
        refs.update(forecast.get("resolution", {}).get("refs", []))
        validate_refs_path(
            refs, sources, paths, record["claims"][key]["path"], "verification." + key
        )
    levels = {}
    main = record.get("consumption")
    if main:
        within(main["path"])
        levels[main["path"]] = main
    extra = record.get("path_consumption", [])
    require(isinstance(extra, list), "path_consumption 应为数组")
    for item in extra:
        obj(item, "path level refs reason", name="path_consumption")
        path = validate_path(paths, item["path"], "D6.path")
        within(path)
        require(path not in levels, "同一路径 D6 重复")
        integer(item["level"], 0, 4, "D6")
        string(item["reason"], "D6.reason")
        refs = evidence(item["refs"], sources, {"content"}, "D6")
        validate_refs_path(refs, sources, paths, path, "D6")
        levels[path] = item
    output = {}
    if "path_consumption" in record:
        output["D6_by_path"] = levels
    if "av_checks" in record:
        output["av_checks"] = review_av(record)
    return output
