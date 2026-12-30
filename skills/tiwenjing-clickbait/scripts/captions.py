"""Offline SRT/WebVTT cue parsing. Times are integer milliseconds."""

import re
from html import unescape

from review import flag, require, string

TIMESTAMP = re.compile(r"(?:(\d{2,}):)?([0-5]\d):([0-5]\d)[.,](\d{3})")
CUE_TAGS = re.compile(r"</?(?:c|i|b|u|ruby|rt|v|lang)(?:[. ][^>]*)?>|<\d+:\d+[^>]*>")
MAX_CUES = 5000
MAX_TEXT = 1_000_000


def ms(text):
    match = TIMESTAMP.fullmatch(text)
    require(match and len(match[1] or "") <= 6, "字幕时间码无效")
    h, m, s, frac = (int(part or "0") for part in match.groups())
    return ((h * 60 + m) * 60 + s) * 1000 + frac


def stamp(millis):
    seconds, frac = divmod(millis, 1000)
    minutes, sec = divmod(seconds, 60)
    hour, minute = divmod(minutes, 60)
    return f"{hour:02}:{minute:02}:{sec:02}.{frac:03}"


def parse_captions(text):
    return caption_report(text)["cues"]


def caption_report(text, allow_empty_vtt=False):
    """Keep overlapping and repeated cues. Reject malformed blocks rather than dropping them."""
    flag(allow_empty_vtt, "allow_empty_vtt")
    string(text, "字幕")
    require(len(text) <= MAX_TEXT, "字幕过长，请分段")
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip()
    blocks = re.split(r"\n[ \t]*\n(?:[ \t]*\n)*", text)
    webvtt = re.match(r"WEBVTT(?:[ \t\n]|$)", blocks[0]) is not None
    if webvtt:
        header = blocks.pop(0)
        require("-->" not in header, "WebVTT 头后需要空行")
        require("X-TIMESTAMP-MAP" not in header, "分段流需先将字幕映射至作品时间轴")
    cues, empty = [], []
    ordinal = 0
    for i, block in enumerate(blocks, 1):
        lines = block.strip().splitlines()
        require(lines, f"字幕块 {i} 为空")
        if webvtt and re.match(r"^(?:NOTE|STYLE|REGION)(?:[ \t]|$)", lines[0]):
            continue
        pos = 0 if "-->" in lines[0] else 1
        err = f"字幕块 {i} 格式错误"
        ordinal += 1
        require(ordinal <= MAX_CUES, "字幕条目过多，请分段")
        require(len(lines) >= pos + 1, err)
        parts = lines[pos].split("-->")
        require(len(parts) == 2 and parts[1].strip(), err)
        start, end = ms(parts[0].strip()), ms(parts[1].split()[0])
        require(end > start, f"字幕块 {i} 结束时间必须晚于开始")
        if len(lines) == pos + 1:
            # Only accept timing-only WebVTT. Broken markup or truncated SRT stays an error.
            require(webvtt and allow_empty_vtt, err)
            timestamp = r"(?:[0-9]{2,6}:)?[0-5][0-9]:[0-5][0-9]\.[0-9]{3}"
            require(
                re.fullmatch(
                    timestamp
                    + r"[ \t]+-->[ \t]+"
                    + timestamp
                    + r"(?:[ \t]+(?:align|line|position|size|vertical|region):[^\s]+)*",
                    lines[pos],
                ),
                err,
            )
            empty.append(dict(index=ordinal, start_ms=start, end_ms=end))
            continue
        raw = "\n".join(lines[pos + 1 :]).strip()
        require("-->" not in raw, err)
        plain = unescape(CUE_TAGS.sub("", raw)).strip()
        require(plain, err)
        cues.append(
            dict(
                index=ordinal,
                start_ms=start,
                end_ms=end,
                text=plain,
                at=f"字幕 {stamp(start)}–{stamp(end)}",
            )
        )
    require(cues, "无有效字幕")
    if allow_empty_vtt:
        return dict(cues=cues, timed=ordinal, empty=empty, check_tail=cues[-1]["index"] != ordinal)
    return dict(cues=cues)
