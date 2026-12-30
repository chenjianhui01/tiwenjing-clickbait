"""Bounded, local-only evidence collection. No inference, network or model calls."""

import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

from captions import caption_report, stamp
from review import integer, obj, require, string

MAX_PIXELS = 24_000_000
MAX_ASSETS = 24
MAX_FRAMES = 24
VIDEO_FORMATS = {
    ".mp4": "mov",
    ".m4v": "mov",
    ".mov": "mov",
    ".mkv": "matroska",
    ".webm": "matroska",
}
IMAGE_FORMATS = (".png", ".jpg", ".jpeg", ".webp")
PTS = re.compile(r"Parsed_showinfo_\d+[^\n]*?\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:([-+.eE\d]+)")


def local_file(root, path):
    """Manifest paths must stay within its directory, including symlink targets."""
    name = Path(string(path, "path"))
    require(not name.is_absolute() and ".." not in name.parts, "只允许素材目录内的相对路径")
    location = (root / name).resolve()
    require(root in location.parents, "素材路径越过目录边界")
    require(location.is_file(), "本地文件不存在")
    return location


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(part)
    return digest.hexdigest()


def binary(name):
    location = shutil.which(os.environ.get("CLICKBAIT_" + name.upper(), name))
    require(location, "未找到 " + name + "，请配置 CLICKBAIT_" + name.upper())
    return location


def execute(args, timeout=20):
    try:
        return subprocess.run(
            args, stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=timeout
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("本地媒体工具超时") from exc
    except subprocess.CalledProcessError as exc:
        raise ValueError("工具无法处理素材，请检查格式或 OCR 语言包") from exc


def add_ocr(row, path, lang, warnings):
    if not lang:
        return
    try:
        raw = execute([binary("tesseract"), str(path), "stdout", "-l", lang, "--psm", "6"])
        text = raw.stdout.decode("utf8").strip()
        if text:
            row["candidate"] = text[:12000]
            if len(text) > 12000:
                warnings.append("OCR 文字已截断")
        else:
            warnings.append(row["at"] + " 未识别出文字")
    except (ValueError, OSError) as exc:
        warnings.append("OCR " + str(exc))


def image(path, spec, out, result):
    require(path.suffix.lower() in IMAGE_FORMATS, "图片仅支持 PNG、JPEG、WebP")
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise ValueError("图片区域处理需要可选依赖 Pillow") from exc
    try:
        with Image.open(path, formats=("PNG", "JPEG", "WEBP")) as im:
            require(im.width * im.height <= MAX_PIXELS, "图片过大，请先提供缩略图")
            require(getattr(im, "n_frames", 1) == 1, "动态图请按视频分帧")
            im = ImageOps.exif_transpose(im)
            result["dimensions"] = [im.width, im.height]
            box = spec.get("region", [0, 0, im.width, im.height])
            require(
                isinstance(box, list) and len(box) == 4 and all(type(n) is int for n in box),
                "region 取 [left, top, right, bottom] 像素整数",
            )
            left, top, right, bottom = box
            require(
                0 <= left < right <= im.width and 0 <= top < bottom <= im.height, "图片区域越界"
            )
            dest = out / (spec["id"] + ".png")
            crop = im.crop(box).convert("RGBA")
            crop.info.clear()
            crop.save(dest)
    except Image.DecompressionBombError as exc:
        raise ValueError("图片尺寸超限") from exc
    row = dict(at=f"图片 {spec['id']} 像素区域 {box}", region=box, file=dest.name)
    add_ocr(row, dest, spec.get("ocr"), result["warnings"])
    result["observations"]["image"] = row


def ffmpeg(path, seek=None):
    fmt = VIDEO_FORMATS.get(path.suffix.lower())
    require(fmt, "支持本地 MP4、MOV、M4V、MKV 或 WebM")
    cmd = [binary("ffmpeg"), "-nostdin", "-hide_banner", "-nostats", "-threads", "2"]
    if seek is not None:
        cmd += ["-ss", f"{seek / 1000:.3f}"]
    return cmd + [
        "-copyts",
        "-start_at_zero",
        "-protocol_whitelist",
        "file",
        "-f",
        fmt,
        "-i",
        str(path),
        "-map",
        "0:v:0",
        "-an",
        "-sn",
        "-dn",
    ]


def probe(path):
    raw = execute(ffmpeg(path) + ["-frames:v", "1", "-f", "null", "-"])
    log = raw.stderr.decode("utf8", "replace")
    duration = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", log)
    require(duration, "无法读取视频时长")
    millis = round((int(duration[1]) * 3600 + int(duration[2]) * 60 + float(duration[3])) * 1000)
    require(millis > 0, "视频时长为零")
    return millis, bool(re.search(r"Stream .*Audio:", log))


def pts(log):
    return [round(float(x) * 1000) for x in PTS.findall(log.decode("utf8", "replace"))]


def scene_times(path):
    # Bounded first 3 minutes for scene changes. Uniform samples span the whole file.
    cmd = ffmpeg(path) + [
        "-vf",
        r"trim=duration=180,scale=320:-1,select=gt(scene\,0.035),showinfo",
        "-frames:v",
        "6",
        "-f",
        "null",
        "-",
    ]
    return pts(execute(cmd, timeout=30).stderr)[:6]


def frame(path, t):
    vf = r"scale=w=min(1280\,iw):h=min(1280\,ih):force_original_aspect_ratio=decrease,showinfo"
    res = execute(
        ffmpeg(path, t) + ["-vf", vf, "-frames:v", "1", "-c:v", "png", "-f", "image2pipe", "-"]
    )
    times = pts(res.stderr)
    require(times and res.stdout.startswith(b"\x89PNG\r\n\x1a\n"), "此时点没有可解码的视频帧")
    return times[0], res.stdout


def video(path, spec, out, result):
    samples = integer(spec.get("samples", 5), 0, 12, "samples")
    explicit = spec.get("times_ms", [])
    require(type(explicit) is list and len(explicit) <= 12, "times_ms 最多 12 项")
    require(type(spec.get("scenes", False)) is bool, "scenes 应为布尔值")
    require(samples or explicit or spec.get("scenes"), "没有指定采样点")
    duration, has_audio = probe(path)
    result.update(duration_ms=duration, has_audio=has_audio, sampled=True)
    plan = {}
    for t in explicit:
        integer(t, 0, duration - 1, "times_ms")
        plan.setdefault(t, []).append("requested")
    for i in range(samples):
        t = round(max(0, duration - 250) * i / max(1, samples - 1))
        plan.setdefault(t, []).append("uniform")
    if spec.get("scenes"):
        result["scene_window_ms"] = min(duration, 180000)
        try:
            for t in scene_times(path):
                if len(plan) >= MAX_FRAMES:
                    result["warnings"].append("已达采样上限")
                    break
                if 0 <= t < duration:
                    plan.setdefault(t, []).append("scene")
        except ValueError as exc:
            result["warnings"].append("场景检测失败 " + str(exc))
    for target, reasons in sorted(plan.items()):
        try:
            actual, raw = frame(path, target)
        except ValueError as exc:
            result["warnings"].append(f"{target}ms " + str(exc))
            continue
        key = "ms" + str(actual)
        previous = result["observations"].get(key)
        if previous:
            previous["requests"].append(target)
            previous["sampling"] = sorted(set(previous["sampling"] + reasons))
            continue
        dest = out / f"{spec['id']}-{actual}.png"
        dest.write_bytes(raw)
        row = dict(
            at=f"视频 {spec['id']} {stamp(actual)}",
            pts_ms=actual,
            requests=[target],
            sampling=reasons,
            file=dest.name,
        )
        add_ocr(row, dest, spec.get("ocr"), result["warnings"])
        result["observations"][key] = row
    require(result["observations"], "没有可用帧，请检查采样时段和编码")


def inspect(root, spec, out):
    kind = spec["kind"]
    path = local_file(root, spec["path"])
    limit = {"image": 32 * 1024**2, "captions": 4 * 1024**2, "video": 2 * 1024**3}[kind]
    require(0 < path.stat().st_size <= limit, "素材为空或过大")
    if "ocr" in spec:
        require(
            re.fullmatch(
                r"[a-zA-Z0-9_]{1,32}(?:\+[a-zA-Z0-9_]{1,32}){0,3}", string(spec["ocr"], "ocr")
            ),
            "OCR 语言名称无效",
        )
    result = dict(
        kind=kind, stage=spec["stage"], sha256=fingerprint(path), observations={}, warnings=[]
    )
    if kind == "captions":
        require(path.suffix.lower() in (".srt", ".vtt"), "字幕请提供 SRT/VTT 文件")
        report = caption_report(
            path.read_text(encoding="utf-8-sig"), spec.get("allow_empty_vtt", False)
        )
        result["observations"] = {"cue" + str(c["index"]): c for c in report.pop("cues")}
        if report:
            result.update(report)
            if report["empty"]:
                result["warnings"].append(
                    f"已单列 {len(report['empty'])} 个无文字时间段，不能推断无声"
                )
            if report["check_tail"]:
                result["warnings"].append("末段空白，请复核字幕是否截断")
    elif kind == "image":
        image(path, spec, out, result)
    else:
        video(path, spec, out, result)
    result["status"] = "partial" if result["warnings"] else "ready"
    return result


def validate_assets(specs):
    require(isinstance(specs, list) and 1 <= len(specs) <= MAX_ASSETS, "assets 需要 1～24 个素材")
    seen = set()
    options = {
        "captions": "allow_empty_vtt",
        "image": "region ocr",
        "video": "samples times_ms scenes ocr",
    }
    for asset in specs:
        obj(asset, name="asset")
        kind = string(asset.get("kind"), "kind")
        require(kind in options, "不支持的媒体类型")
        obj(asset, "id path stage kind", options[kind], name="asset")
        if "allow_empty_vtt" in asset:
            require(type(asset["allow_empty_vtt"]) is bool, "allow_empty_vtt 应为布尔值")
        key = string(asset["id"], "asset.id")
        require(
            re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{0,31}", key) and key.lower() not in seen,
            "素材 ID 无效或重复",
        )
        seen.add(key.lower())
        require(asset["stage"] in ("display", "content"), "stage 应为 display 或 content")
        string(asset["path"], "path")
