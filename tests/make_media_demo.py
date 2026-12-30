"""Create our own local pricing-card fixtures. No third-party recordings or fonts are distributed."""

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DEFAULT_FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"


def card(dest, heading, detail, font, color):
    img = Image.new("RGB", (960, 540), "#f3f6fa")
    pen = ImageDraw.Draw(img)
    pen.rounded_rectangle((36, 30, 924, 505), 25, fill="white", outline="#ccd7e6", width=2)
    pen.text((480, 175), heading, anchor="mm", font=ImageFont.truetype(font, 86), fill=color)
    pen.line((135, 291, 825, 291), fill="#d6e2eb", width=4)
    pen.text((480, 386), detail, anchor="mm", font=ImageFont.truetype(font, 45), fill="#1e324d")
    img.save(dest)


def build(out, font):
    out.mkdir(parents=True, exist_ok=False)
    for name in ["clip.vtt", "clip.srt", "media.json"]:
        shutil.copyfile(HERE / "fixtures" / name, out / name)
    card(out / "cover.png", "所有人永久免费", "剪辑软件收费调整", font, "#07599d")
    card(out / "price.png", "每月 29 元", "仅限新用户免费试用七天", font, "#ab3429")
    with tempfile.TemporaryDirectory(dir=out) as td:
        for i, (title, text, color) in enumerate(
            [
                ("版本说明", "本期介绍剪辑软件", "#194b8b"),
                ("新用户试用", "免费体验七天", "#08735d"),
                ("到期后收费", "每月 29 元", "#ab3429"),
            ]
        ):
            card(Path(td) / f"{i}.png", title, text, font, color)
        subprocess.run(
            [
                os.getenv("CLICKBAIT_FFMPEG", "ffmpeg"),
                "-nostdin",
                "-v",
                "error",
                "-framerate",
                "1/2",
                "-i",
                str(Path(td) / "%d.png"),
                "-vf",
                "fps=10",
                "-c:v",
                "mpeg4",
                "-q:v",
                "2",
                "-pix_fmt",
                "yuv420p",
                "-an",
                str(out / "demo.mp4"),
            ],
            check=True,
            timeout=30,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--font", default=DEFAULT_FONT)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    build(args.out, args.font)
