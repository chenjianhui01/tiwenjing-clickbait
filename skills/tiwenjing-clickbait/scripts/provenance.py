"""Structural guardrails for media records produced by collect.py."""

import re

from review import obj, require, string

UNREVIEWED = "工具取证尚未由宿主复核"


def validate_materials(record):
    materials = obj(record.get("materials", {}), name="materials")
    scope = record["scope"]
    bound = set()
    for key, item in materials.items():
        obj(item, "kind stage status warnings coverage note locations", "sha256 review_basis", key)
        require(item["kind"] in ("image", "video", "captions"), "无效素材类型")
        require(item["stage"] in ("display", "content"), "无效素材阶段")
        require(item["status"] in ("ready", "partial", "unavailable"), "无效素材状态")
        require(item["coverage"] in ("unseen", "partial", "reviewed"), "无效素材覆盖")
        require(
            isinstance(item["warnings"], list)
            and all(isinstance(w, str) for w in item["warnings"]),
            "无效警告",
        )
        string(item["note"], key + ".note")
        if item["coverage"] != "unseen":
            require(item["note"].strip() != UNREVIEWED, key + " 请说明实际复核范围")
        if item["kind"] == "video" and item["coverage"] == "reviewed":
            string(item.get("review_basis"), key + ".review_basis 应说明抽帧之外的核查依据")
        else:
            require("review_basis" not in item, "review_basis 仅用于已充分复核的视频")
        locations = obj(item["locations"], name=key + ".locations")
        for at in locations.values():
            string(at, key + ".locations")
        if item["status"] == "unavailable":
            require(item["coverage"] == "unseen" and not locations, "未取得的素材不能标为已看")
        else:
            require(
                locations and re.fullmatch("[a-f0-9]{64}", string(item.get("sha256"), "sha256")),
                "已取证的素材缺少定位或摘要",
            )
        if item["coverage"] != "reviewed":
            require(not scope[item["stage"] + "_complete"], key + " 尚未充分复核")
        if item["kind"] in ("image", "video") and item["stage"] == "display":
            require(scope["sensory"] != "na", "含封面或视频展示时感官项适用")
    for source in record["sources"].values():
        if "observation" not in source:
            continue
        ref = obj(source["observation"], "asset key", name="observation")
        asset = string(ref["asset"], "asset")
        name = string(ref["key"], "key")
        require(asset in materials, "素材引用不存在")
        item = materials[asset]
        require(
            item["coverage"] != "unseen" and source["stage"] == item["stage"], "素材未核或阶段不符"
        )
        require(item["locations"].get(name) == source["at"], "证据定位与素材索引不一致")
        if record["version"] == "0.4":
            expected = "caption" if item["kind"] == "captions" else "visual"
            require(source["origin"] == expected, "素材索引不能替代其他模态的证据")
        bound.add(asset)
    for key, item in materials.items():
        if item["coverage"] != "unseen":
            require(key in bound, key + " 已复核素材需绑定证据位置")
