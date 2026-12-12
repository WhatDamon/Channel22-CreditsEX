import runtime as rt
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from math import *
from pathlib import Path
from functools import lru_cache
from bisect import bisect_right
import sys, os, random, re, ctypes, subprocess as sp, numpy as np

W, H, F = 1280, 720, 30
N = "#090a21"
P = "#fff3d7"
R = "#ff5140"
B = "#343aff"
A = "#71f4e2"
Y = "#ffbc4e"
V = "#9c81ff"
D = "#262657"
fonts = [
    "Menlo.ttc",
    "Supplemental/Impact.ttf",
    "Supplemental/Georgia Italic.ttf",
    "Supplemental/Arial Black.ttf",
    "Supplemental/Arial Unicode.ttf",
]


@lru_cache(None)
def face(f, n):
    return rt.load(fonts[f], n)


@lru_cache(450)
def mask(s, f, w, h):
    font = face(f, 160)
    a, b, c, d = font.getbbox(s)
    m = Image.new("L", (max(c - a, 1), max(d - b, 1)))
    ImageDraw.Draw(m).text((-a, -b), s, font=font, fill=255)
    return m.resize((w, h), Image.Resampling.BILINEAR)


def word(s, x, y, w, h, c=P, f=1):
    w, h = max(1, int(w)), max(1, int(h))
    x, y = int(x - w / 2), int(y - h / 2)
    im.paste(c, (x, y, x + w, y + h), mask(s, f, w, h))


def txt(s, x, y, n=18, c=P, f=0, anchor="mm"):
    dr.text((x, y), s, c, font=face(f, n), anchor=anchor)


def line(p, c=P, w=1):
    dr.line(p, c, w)


def rect(x, y, u, v, c):
    dr.rectangle((x, y, u, v), c)


def dot(x, y, r, c):
    dr.ellipse((x - r, y - r, x + r, y + r), c)


def ring(x, y, r, c, w=1):
    dr.ellipse((x - r, y - r, x + r, y + r), outline=c, width=w)


def clamp(z):
    return max(0, min(1, z))


def blend(a, b, z):
    return tuple(
        round(i + (j - i) * clamp(z))
        for i, j in zip(
            Image.new("RGB", (1, 1), a).getpixel((0, 0)),
            Image.new("RGB", (1, 1), b).getpixel((0, 0)),
        )
    )


def canvas(c=N):
    global im, dr
    im = Image.new("RGB", (W, H), c) if isinstance(c, (str, tuple)) else c.copy()
    dr = ImageDraw.Draw(im)


@lru_cache(6)
def sky(kind):
    # Pixel-painted layers of cloud, window lights and water
    rng = np.random.default_rng(546)
    g = random.Random(179)
    w, h = 900, 360
    pal = [
        ["#090832", "#403ba1", "#e06995", "#ffb070"],
        ["#040919", "#122953", "#28759a", "#85dddc"],
        ["#150e3f", "#833e92", "#fa6264", "#ffce75"],
    ][kind]
    colors = [Image.new("RGB", (1, 1), c).getpixel((0, 0)) for c in pal]
    arr = np.tile(
        np.array(
            [np.interp(np.arange(h), [0, 110, 210, 268], c) for c in zip(*colors)]
        ).T[:, None, :],
        (1, w, 1),
    )
    noise = sum(
        np.asarray(
            Image.fromarray(rng.normal(size=(j, j * 2)).astype("f")).resize((w, h), 3)
        )
        * j**-0.42
        for j in [6, 12, 24, 48, 96, 192]
    )
    y, x = np.mgrid[:h, :w]
    noise += 0.12 * np.sin(y / 15 + x / 87)
    arr *= np.select(
        [noise > 0.32, noise > 0.15, noise > 0.095], [0.48, 0.66, 1.12], 1
    )[:, :, None]
    pic = Image.fromarray(arr.clip(0, 255).astype("uint8"))
    q = ImageDraw.Draw(pic)
    for i in range(490):
        u = g.randrange(w)
        v = g.randrange(175)
        q.point((u, v), g.choice([P, V, "#6667ba"]))
    for j in range(3):
        for u in range(0, w, 9 + 5 * j):
            k = g.randint(8, 24)
            v = int(
                258
                - g.uniform(12, 46)
                - g.uniform(0, 87) * max(0, cos(u / 61)) ** 5
                + 13 * j
            )
            c = ["#543664" if kind != 1 else "#215179", "#211c49", N][j]
            q.rectangle((u, v, u + k, 273), c)
            q.rectangle((u + 3, v - 3, u + k - 4, v), c)
            if g.random() < 0.32:
                q.line((u + 4, v, u + 4, v - 15), c)
                q.point((u + 4, v - 15), R)
            for b in range(v + 3, 266, 4):
                for a in range(u + 2, u + k - 1, 4):
                    if g.random() < 0.34:
                        q.line(
                            (a, b, a + 1, b),
                            g.choice([Y, P, "#876387", A if kind == 1 else "#ff8677"]),
                        )
    q.rectangle((0, 269, w, h), N)
    for i in range(6500):
        u = g.randrange(w)
        v = g.randrange(270, h)
        q.line(
            (u, v, u + g.randrange(1, 13), v),
            pic.getpixel((u, max(0, 266 - int((v - 270) * g.random()))))
            if g.random() < 0.56
            else D,
        )
    return pic.resize((1800, 720), 0)


def mast(x, y, h):
    for s in [-1, 1]:
        line((x, y, x + s * h * 0.094, y + h), N, 7)
        line((x, y + 0.3 * h, x + s * h * 0.52, y + h), N, 2)
    for i in range(1, 21):
        a = h * i / 20
        b = h * (i + 1) / 20
        line((x - 0.094 * a, y + a, x + 0.094 * a, y + a), N, 4)
        for s in [-1, 1]:
            line((x + s * 0.094 * a, y + a, x - s * 0.094 * b, y + b), N, 3)
    for i in range(4, 19, 4):
        a = h * i / 20
        line((x - 0.14 * a, y + a, x + 0.14 * a, y + a), N, 8)
        dot(x, y + a, 3, R)
    line((x, y - 43, x, y + 40), N, 6)
    dot(x, y - 43, 5, R if beat % 2 < 1 else "#77253c")
    dot(x, y - 43, 2, P)


def eye(x, y, r, c=P, bg=N):
    k = 0.12 + 0.88 * min(1, abs((beat + 0.2) % 8 - 4) * 3)
    p = [
        (x + r * cos(i * pi / 100), y + r * k * 0.57 * sin(i * pi / 100) ** 3)
        for i in range(201)
    ]
    dr.polygon(p, c)
    dot(x, y, 0.52 * r * k, bg)
    dot(x, y, 0.33 * r * k, c)
    dot(x, y, 0.235 * r * k, bg)
    dot(x - 0.12 * r * k, y - 0.12 * r * k, 0.08 * r * k, c)


beat = 0
fonts.extend(
    ["Supplemental/Times New Roman Bold Italic.ttf", "Supplemental/Georgia.ttf"]
)
root = rt.OUT / "covers"
root.mkdir(exist_ok=True)
for W, H, ratio in [(3200, 1800, "16x9"), (2400, 1800, "4x3")]:
    wide = W == 3200
    left = 175 if wide else 144
    x = round(W * 0.806)
    y = 510 if wide else 480
    offset = 220 if wide else 272
    canvas(sky(0).crop((offset, 0, offset + W // 3, 600)).resize((W, H), 0))
    # Contrast the stars and the luminous water with a dark sky.
    yy, xx = np.ogrid[:H, :W]
    shade = (0.62 + 0.42 * np.exp(-(((yy - 1160) / 335) ** 2))) * (
        1 - 0.12 * ((xx - W / 2) / (W / 2)) ** 2
    )
    canvas(
        Image.fromarray(
            (np.asarray(im) * shade[:, :, None]).clip(0, 255).astype("uint8")
        )
    )
    ocean = im.crop((0, 1425, W, H))
    im.paste(ocean.resize((W, 375), 0), (0, 1425))
    # Carrier rings and a sunset behind the mast.
    layer = im.copy()
    for r in [300, 382, 489, 625, 794, 1004, 1265]:
        ring(x, y, r, "#ffb786", 4)
    canvas(Image.blend(layer, im, 0.41))
    radius = 245 if wide else 211
    for j in range(-radius, radius + 1):
        a = int(sqrt(radius**2 - j * j))
        q = (j + radius) / 2 / radius
        if q > 0.62 and (j % 25) < (q - 0.62) * 47:
            continue
        line((x - a, y + j, x + a, y + j), blend("#fff09b", "#ff4449", q), 1)
    eye(x, y - 15, 0.81 * radius, N, "#ffbd66")
    # Render the tower at twice the stroke weight of the BGA.
    img = im.copy()
    canvas("#000000")
    mast(x // 2, (y + radius + 87) // 2, (1352 - y - radius - 87) // 2)
    m = im.crop((0, 0, W // 2, H // 2)).resize((W, H), 0)
    canvas(img)
    im.paste(m, (0, 0), m.convert("L").point(lambda a: 255 if a else 0))
    dot(x, y + radius, 10, R)
    dot(x, y + radius, 5, P)
    top = 238 if wide else 321
    for j, c in enumerate([R, "#ff8c43", Y]):
        rect(left + 185, top - 24 + 19 * j, left + 403, top - 13 + 19 * j, c)
    word("22", left + 76, top, 152, 106, Y, 5)
    for j in (5, 0):
        txt(
            "Pictures by",
            left + 455 + j,
            top + j,
            75 if wide else 67,
            N if j else "#ffc773",
            2,
            "lm",
        )
        txt(
            "GPT 6.3 Astra",
            left + (883 if wide else 837) + j,
            top - 3 + j,
            102 if wide else 92,
            N if j else P,
            6,
            "lm",
        )
    w = 1710 if wide else 1250
    h = 530 if wide else 432
    cy = 680 if wide else 738
    for j, c in [(40, N), (29, "#6b2555"), (20, "#fc5a3b"), (10, "#ffb346"), (0, P)]:
        word("Credits", left + w / 2 + j, cy + j, w, h, c, 2)
    for j, c in [(13, N), (0, "#ffcb63")]:
        word(
            "EX",
            left + w + 134 + j,
            cy - h * 0.42 + j,
            252 if wide else 209,
            161 if wide else 135,
            c,
            5,
        )
    for j, c in [(6, N), (0, P)]:
        word("F R U M S", left + 317 + j, cy + h / 2 + 159 + j, 585, 87, c, 3)
    a = np.array(im)
    a[:, :, 0] = np.roll(a[:, :, 0], -2, 1)
    a[:, :, 2] = np.roll(a[:, :, 2], 3, 1)
    a = (
        (
            a * np.where(yy % 5 == 0, 0.86, 1.02)[:, :, None]
            + np.random.default_rng(22).normal(0, 3, (H, W, 1))
        )
        .clip(0, 255)
        .astype("uint8")
    )
    pic = Image.fromarray(a)
    pic.save(root / f"Credits-EX-{ratio}.png")
    pic.save(root / f"Credits-EX-{ratio}.jpg", quality=88, subsampling=0)
