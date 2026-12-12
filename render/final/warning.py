import runtime as rt
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
import subprocess as sp
import sys

root = rt.OUT
cache = root
base = root / "final.mp4"
img = Image.new("RGB", (1280, 720), "black")
d = ImageDraw.Draw(img)
cream = "#fff4d9"
gold = "#ffcf79"
navy = "#101a49"
d.rectangle((160, 0, 1119, 719), navy)
fonts = ["Times New Roman Bold Italic", "Arial Unicode", "Arial Bold", "Georgia"]


def title(y, s, n, f, c=cream, weight=0):
    font = rt.load("Supplemental/" + fonts[f] + ".ttf", n)
    x0, y0, x1, y1 = font.getbbox(s)
    assert x1 - x0 < 872, (s, x1 - x0)
    for off, ink in [(3, "#050827"), (0, c)]:
        d.text(
            (640 - (x0 + x1) // 2 + off, y - (y0 + y1) // 2 + off),
            s,
            font=font,
            fill=ink,
            stroke_width=weight,
        )


for j, c in enumerate(["#e26949", "#f69a47", gold]):
    for x in [281, 717]:
        d.rectangle((x, 73 + j * 8, x + 282, 77 + j * 8), c)
title(81, "22", 81, 0, gold)
title(174, "光敏性癫痫警告", 51, 1, gold, 1)
title(237, "Photosensitive Epilepsy Warning", 47, 0)
title(332, "本片含强烈闪光和快速变化的高对比度图案，", 34, 1)
title(383, "可能诱发癫痫发作。对闪光敏感者请勿观看。", 34, 1)
title(484, "Flashing lights and rapidly changing patterns", 34, 3)
title(532, "in this video may trigger seizures.", 34, 3)
title(595, "If you are photosensitive, please do not watch.", 34, 2, gold)
# Fixed phosphor shading, without temporal noise or moving scan lines.
y, x = np.ogrid[:720, :1280]
shade = (1 - 0.085 * (((x - 640) / 480) ** 2 + ((y - 360) / 360) ** 2)) * np.where(
    y % 3 == 0, 0.92, 1.03
)
img = Image.fromarray(
    np.clip(
        np.asarray(img.filter(ImageFilter.GaussianBlur(0.42))) * shade[:, :, None],
        0,
        255,
    ).astype("uint8")
)
card = root / "PSE.png"
img.save(card)


def run(*args):
    sp.check_call(["ffmpeg", "-v", "error", "-y", *args])


intro = cache / "intro.mp4"
run(
    "-loop",
    "1",
    "-framerate",
    "30",
    "-i",
    card,
    "-vf",
    "fade=out:st=11:d=0.85",
    "-frames:v",
    "360",
    "-pix_fmt",
    "yuv420p",
    "-c:v",
    "libx264",
    "-crf",
    "14",
    "-video_track_timescale",
    "15360",
    intro,
)
playlist = cache / "list.ffconcat"
playlist.write_text(f"file '{intro.name}'\nduration 12\nfile '{base.name}'\n")
run(
    "-f",
    "concat",
    "-safe",
    "0",
    "-i",
    playlist,
    "-itsoffset",
    "12",
    "-i",
    base,
    "-map",
    "0:v",
    "-map",
    "1:a",
    "-c",
    "copy",
    "-movflags",
    "+faststart",
    root / "final-PSE.mp4",
)
