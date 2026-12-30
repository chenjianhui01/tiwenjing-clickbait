"""Return bounded next actions. An action plan never changes a result or performs IO."""

from review import flag, integer, obj, require, string
from verification import moment

MODES = ("quick", "standard", "deep")
DEEP_REASONS = {
    "source_dispute",
    "official",
    "research",
    "current_policy",
    "high_impact",
    "unsupported",
}
STANDARD_REASONS = {
    "strong_hook",
    "numeric",
    "benefit",
    "conflict",
    "disclosure",
    "prediction",
    "key_claim",
}
CAPABILITIES = ("vision", "audio", "web")


def plan(request):
    obj(
        request,
        "requested available capabilities risks budget",
        "consent as_of id video_has_audio",
        "plan",
    )
    requested = request["requested"]
    require(requested in MODES + ("auto", "continuous"), "无效请求模式")
    cap = obj(request["capabilities"], "vision audio web", name="capabilities")
    for key in CAPABILITIES:
        flag(cap[key], key)
    media = request["available"]
    require(
        isinstance(media, list)
        and all(
            k in ("display", "body", "cover", "images", "video", "audio", "captions", "external")
            for k in media
        ),
        "available 包含未知类型",
    )
    require("display" in media, "至少提供展示信息")
    risks = request["risks"]
    require(
        isinstance(risks, list)
        and all(type(k) is str and k in DEEP_REASONS | STANDARD_REASONS for k in risks),
        "risks 包含未知原因",
    )
    budget = obj(request["budget"], "max_mode allow_network external_limit", name="budget")
    require(budget["max_mode"] in MODES, "max_mode 无效")
    integer(budget["external_limit"], 0, 100, "external_limit")
    network = (
        flag(budget["allow_network"], "allow_network")
        and cap["web"]
        and budget["external_limit"] > 0
    )
    gaps = []
    need = []
    media = set(media)
    if "video_has_audio" in request:
        require("video" in media, "video_has_audio 仅用于视频")
        flag(request["video_has_audio"], "video_has_audio")
    has_sound = "audio" in media or ("video" in media and request.get("video_has_audio", True))
    can_read_content = bool(
        "body" in media
        or "captions" in media
        or (cap["vision"] and media & {"video", "images"})
        or (cap["audio"] and has_sound)
    )
    level = (
        2
        if DEEP_REASONS.intersection(risks) or "external" in media
        else int(bool(risks) or can_read_content)
    )
    desired = level if requested in ("auto", "continuous") else MODES.index(requested)
    target = min(desired, MODES.index(budget["max_mode"]))
    if target < desired:
        gaps.append("mode_budget")
    if media & {"cover", "images", "video"} and not cap["vision"]:
        gaps.append("visual_unavailable")
    if has_sound and not cap["audio"]:
        gaps.append("audio_unavailable")
    actions = ["inspect_display", "freeze_claims"]
    if target >= 1:
        if can_read_content:
            actions.append("verify_content")
            if cap["vision"] and "video" in media:
                actions.append("verify_frames")
            if cap["vision"] and "images" in media:
                actions.append("verify_images")
            if cap["audio"] and has_sound:
                actions.append("verify_audio")
            if "captions" in media:
                actions.append("verify_captions")
        else:
            need.append("content")
            gaps.append("content_unavailable")
            target = 0
    if target == 2:
        if "external" in media:
            actions.append("verify_supplied_sources")
        else:
            target = 1
            if network:
                need.append("host_retrieve_primary_sources")
            else:
                gaps.append("external_unavailable_or_not_authorized")
    consent = request.get("consent")
    followup = None
    if requested == "continuous":
        if consent is None:
            gaps.append("explicit_consent_required")
        else:
            obj(consent, "id until sources interval_hours max_checks stop", name="consent")
            require(string(request.get("id"), "id") == consent["id"], "授权对象不符")
            require(
                moment(request.get("as_of"), "as_of") < moment(consent["until"], "until"),
                "持续核查授权已过期",
            )
            require(isinstance(consent["sources"], list) and consent["sources"], "必须限定来源")
            for item in consent["sources"]:
                string(item, "source")
            integer(consent["interval_hours"], 1, 8760, "interval_hours")
            integer(consent["max_checks"], 1, 1000, "max_checks")
            string(consent["stop"], "stop")
            followup = consent
    else:
        require(consent is None, "单次核查不接受持续授权")
    return dict(
        requested=requested,
        desired=MODES[desired],
        actionable=MODES[target],
        risks=sorted(set(risks)),
        actions=actions,
        needs=need,
        gaps=gaps,
        network_limit=budget["external_limit"] if "host_retrieve_primary_sources" in need else 0,
        followup=followup,
        monitor_started=False,
    )
