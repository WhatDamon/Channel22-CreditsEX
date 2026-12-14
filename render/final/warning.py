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
    "19",
    "-threads",
    "2",
    "-preset",
    "veryfast",
    "-video_track_timescale",
    "15360",
    intro,
)


# avc1 players can rely exclusively on the first sample description.
def configuration(path):
    return sp.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=extradata,time_base",
            "-show_data",
            str(path),
        ]
    )


playlist = cache / "list.ffconcat"
playlist.write_text(
    f"file '{intro.name}'\nduration 12\nfile '{base.name}'\n", encoding="utf8"
)
if configuration(intro) == configuration(base):
    video = ["-c:v", "copy", "-bsf:v", "filter_units=remove_types=7|8"]
else:
    # Different builds or externally supplied encodes: produce one continuous AVC stream.
    video = [
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "16",
        "-pix_fmt",
        "yuv420p",
        "-r",
        "30",
    ]
run(
    "-f",
    "concat",
    "-safe",
    "0",
    "-i",
    playlist,
    "-i",
    rt.SONG,
    "-map",
    "0:v:0",
    "-map",
    "1:a:0",
    *video,
    "-af",
    "asetpts=PTS-STARTPTS,adelay=12000:all=1",
    "-c:a",
    "aac",
    "-b:a",
    "256k",
    "-ar",
    "44100",
    "-ac",
    "2",
    "-map_metadata",
    "-1",
    "-movflags",
    "+faststart",
    root / "final-PSE.mp4",
)
