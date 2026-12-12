import runtime as rt
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from math import *
from pathlib import Path
from functools import lru_cache
from bisect import bisect_right
import sys, os, random, re, ctypes, subprocess as sp, numpy as np

ROOT = Path(__file__).resolve().parent
TMP = rt.OUT / ROOT.name
TMP.mkdir(exist_ok=True)
LIB = TMP / ("tube.dll" if os.name == "nt" else "tube.so")
track = rt.SONG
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


lyrics, cn = rt.read_cues()
keys = sorted(lyrics)


def analyse():
    x = np.frombuffer(
        sp.check_output(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-i",
                str(track),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "12000",
                "-f",
                "f32le",
                "-",
            ]
        ),
        "<f4",
    )
    n = ceil(len(x) / 400)
    x = np.pad(x, (512, 1200))
    spec = abs(
        np.fft.rfft(
            np.lib.stride_tricks.sliding_window_view(x, 1024)[::400][:n]
            * np.hanning(1024)
        )
    )
    edges = np.unique(np.geomspace(3, 501, 57).astype(int))
    a = np.array([spec[:, l:u].mean(axis=1) for l, u in zip(edges, edges[1:])]).T
    a = np.minimum(1, (a / np.percentile(a, 98, axis=0)) ** 0.65)
    np.save(TMP / "bands", a)


def init():
    global audio, tube, out
    audio = np.load(TMP / "bands.npy")
    tube = ctypes.CDLL(str(LIB)).tube
    out = ctypes.create_string_buffer(W * H * 3)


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


def city(u, kind=0):
    a = int(175 + 145 * sin(0.065 * u))
    canvas(sky(kind).crop((a, 0, a + W, H)))
    x = 952 - 210 * sin(0.065 * u)
    for j in range(6):
        ring(x, 93, ((u * 0.54 + j) / 6 % 1) * 490, "#b6ace0", 1)
    mast(x, 136, 447)
    mast(x + 245, 330, 230)
    for j in range(100):
        a = (j * 2731) % 1280
        b = 547 + (j * 751) % 166
        line(
            (a + 8 * sin(t * 3 + j), b, a + 16 + 13 * sin(t * 3 + j), b),
            [V, Y, D, D][j % 4],
        )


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


def bars():
    canvas()
    cs = [P, Y, A, "#60c481", "#ce4885", R, B]
    for i, c in enumerate(cs):
        rect(i * 183, 0, i * 183 + 183, 482, c)
        rect(i * 183, 482, i * 183 + 183, 536, cs[6 - i] if i % 2 == 0 else N)
    for i in range(12):
        rect(i * 107, 536, i * 107 + 107, 720, (i * 20,) * 3)
    rect(390, 248, 890, 438, N)
    eye(640, 318, 87)
    txt("CH  22    /    BOSTON", 640, 404, 22)


def radar(u):
    canvas("#061525")
    x, y = 890, 333
    for j in range(-10, 11):
        line((0, y + j * 55, W, y + j * 55), "#133549")
        line((x + j * 55, 0, x + j * 55, H), "#133549")
    for j in range(1, 9):
        ring(x, y, 55 * j, "#28616c")
    for j in range(120):
        a = j * pi / 60
        r = 265 if j % 5 else 251
        line((x + r * cos(a), y + r * sin(a), x + 274 * cos(a), y + 274 * sin(a)), A, 2)
    g = random.Random(19)
    for j in range(1500):
        a, b = g.gauss(0, 103), g.gauss(0, 23)
        v = b + 39 * sin(a / 42)
        p = a + 80 * sin(u * 0.4)
        q = v + 0.45 * a - 62 * cos(u * 0.35)
        if hypot(p, q) < 245:
            rect(
                x + p,
                y + q,
                x + p + 5,
                y + 3 + q,
                ("#227e82" if abs(b) > 18 else A if abs(b) > 6 else Y),
            )
    for i in range(44):
        a = u * 1.7 - i * 0.008
        line(
            (x, y, x + 248 * cos(a), y + 248 * sin(a)),
            A if i == 0 else "#36ae97",
            2 if not i else 1,
        )
    dot(x, y, 8, R)
    txt("+ BOS", x + 45, y + 15, 17)


def runway(u):
    # Approach lights converging at a vanishing point under the descending jet.
    city(u, 1)
    rect(0, 520, W, 720, N)
    for j in range(22):
        z = (j + u * 3) % 22 / 22
        y = 520 + 197 * z**3
        for s in [-1, 1]:
            dot(837 + s * (14 + 573 * z**3), y, 1 + 4 * z * z, A)
            dot(837 + s * (7 + 305 * z**3), y, 1 + 4 * z * z, Y)
        dot(837, y, 1 + 4 * z * z, P)
    x = 836 + 31 * cos(u * 0.55)
    y = 258 + 32 * u
    scale = 0.95 - 0.079 * u

    def plane(points, c):
        dr.polygon([(x + a * scale, y + b * scale) for a, b in points], c)

    for s in (-1, 1):
        plane(
            [
                (0, -12),
                (s * 275, -47),
                (s * 290, -66),
                (s * 280, -33),
                (s * 46, 12),
                (0, 19),
            ],
            N,
        )
        plane([(0, -41), (s * 88, -57), (s * 78, -43), (0, -24)], N)
        dot(x + s * 102 * scale, y + 9 * scale, 22 * scale, N)
        ring(x + s * 102 * scale, y + 9 * scale, 18 * scale, D, 2)
        line((x + s * 26 * scale, y, x + s * 26 * scale, y + 54 * scale), N, 5)
        dot(x + s * 26 * scale, y + 54 * scale, 7 * scale, N)
        dot(x + s * 279 * scale, y - 44 * scale, 4, R if s < 0 else A)
        if u % 1 < 0.13:
            dot(x + s * 271 * scale, y - 43 * scale, 6, P)
    plane([(-12, -17), (-4, -126), (5, -126), (12, -17)], N)
    dot(x, y, 35 * scale, N)
    dot(x, y - 124 * scale, 3, R)


# Seven rows of five bits per glyph, leftmost pixel in bit 4.
ROM = dict(
    zip(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .:-%°/↑",
        [
            [14, 17, 17, 31, 17, 17, 17],
            [30, 17, 17, 30, 17, 17, 30],
            [15, 16, 16, 16, 16, 16, 15],
            [30, 17, 17, 17, 17, 17, 30],
            [31, 16, 16, 30, 16, 16, 31],
            [31, 16, 16, 30, 16, 16, 16],
            [15, 16, 16, 23, 17, 17, 15],
            [17, 17, 17, 31, 17, 17, 17],
            [14, 4, 4, 4, 4, 4, 14],
            [7, 2, 2, 2, 2, 18, 12],
            [17, 18, 20, 24, 20, 18, 17],
            [16, 16, 16, 16, 16, 16, 31],
            [17, 27, 21, 21, 17, 17, 17],
            [17, 25, 25, 21, 19, 19, 17],
            [14, 17, 17, 17, 17, 17, 14],
            [30, 17, 17, 30, 16, 16, 16],
            [14, 17, 17, 17, 21, 18, 13],
            [30, 17, 17, 30, 20, 18, 17],
            [15, 16, 16, 14, 1, 1, 30],
            [31, 4, 4, 4, 4, 4, 4],
            [17, 17, 17, 17, 17, 17, 14],
            [17, 17, 17, 17, 17, 10, 4],
            [17, 17, 17, 21, 21, 21, 10],
            [17, 17, 10, 4, 10, 17, 17],
            [17, 17, 10, 4, 4, 4, 4],
            [31, 1, 2, 4, 8, 16, 31],
            [14, 17, 19, 21, 25, 17, 14],
            [4, 12, 4, 4, 4, 4, 14],
            [14, 17, 1, 2, 4, 8, 31],
            [30, 1, 1, 14, 1, 1, 30],
            [2, 6, 10, 18, 31, 2, 2],
            [31, 16, 16, 30, 1, 1, 30],
            [14, 16, 16, 30, 17, 17, 14],
            [31, 1, 2, 4, 8, 8, 8],
            [14, 17, 17, 14, 17, 17, 14],
            [14, 17, 17, 15, 1, 1, 14],
            [0] * 7,
            [0, 0, 0, 0, 0, 6, 6],
            [0, 6, 6, 0, 6, 6, 0],
            [0, 0, 0, 31, 0, 0, 0],
            [25, 25, 2, 4, 8, 19, 19],
            [6, 9, 9, 6, 0, 0, 0],
            [1, 1, 2, 4, 8, 16, 16],
            [4, 14, 21, 4, 4, 4, 4],
        ],
    )
)

fonts.extend(
    ["Supplemental/Arial Bold.ttf", "Supplemental/Times New Roman Bold Italic.ttf"]
)


def raster(s, x, y, sx, sy, c, align=0):
    # Broadcast lettering uses proportional spacing. Keep the receiver OSD separate.
    titles = {
        "LOCAL WEATHER": "Local Weather",
        "OBSERVATIONS": "Observations",
        "TONIGHT": "Tonight",
        "FRIDAY NIGHT": "Friday Night",
        "FRIDAY": "Friday",
        "SATURDAY": "Saturday",
        "BOSTON": "Boston",
        "EASTERN MA": "Eastern Mass.",
        "LOGAN": "Logan",
        "BOSTON / LOGAN": "Boston / Logan",
    }
    f = 6 if s in titles and y < 250 and s != "BOSTON / LOGAN" else 5
    h = sy * 7
    if s in titles:
        s = titles[s]
    elif y >= 270 and align == 0:
        s = (
            s.capitalize()
            .replace("mph", "MPH")
            .replace("Nw ", "NW ")
            .replace("°f", "°F")
            .replace("Low 40s", "Low 40s")
            .replace("w ", "W ")
            if s.startswith("W ")
            else s.capitalize()
            .replace("mph", "MPH")
            .replace("Nw ", "NW ")
            .replace("°f", "°F")
        )
    if s == "High 50-54°F":
        s = "High: low 50s"
    if s == "22":
        f = 3
    ref = face(f, 100)
    a, b, d, e = ref.getbbox(s)
    w = min(
        int((d - a) / (e - b) * h * 0.93),
        {0: 443, 1: 352}.get(align, 620 if y < 160 else 778),
    )
    if s == "22":
        w = 111
    xx = x + (0.5 - align) * w
    for off, col in [(4, "#070925"), (0, c)]:
        word(s, xx + off, y + h / 2 + off, w, h, col, f)


def snow(i):
    rng = np.random.default_rng(i + 71)
    a = rng.integers(0, 256, (360, 440), dtype=np.uint8).astype("f")
    y = np.arange(360)[:, None]
    a = (
        (a - 124) * 1.24
        + 111
        + 18 * np.sin(y * 0.073 + i * 0.25)
        + rng.normal(0, 13, (360, 1))
    )
    a *= 1 - 0.64 * np.exp(-((((y + i * 2) % 360 - 180) / 20) ** 2))
    pic = (
        Image.fromarray(a.clip(0, 255).astype("uint8"))
        .resize((960, 720), 2)
        .convert("RGB")
    )
    canvas("#02030a")
    im.paste(pic, (160, 0))
    if i >= 132:
        osd()


def osd():
    for x in (903, 987):
        for j, bits in enumerate(ROM["2"]):
            for k in range(5):
                if bits & (16 >> k):
                    u = x + 14 * k
                    v = 69 + j * 13
                    rect(u + 3, v + 4, u + 17, v + 17, "#032f18")
    for x in (903, 987):
        for j, bits in enumerate(ROM["2"]):
            for k in range(5):
                if bits & (16 >> k):
                    u = x + 14 * k
                    v = 69 + j * 13
                    rect(u, v, u + 13, v + 12, "#61ff80")


def tune(i):
    n = i - 161
    city(t - 5.36, 0)
    for offset, ink in [(7, N), (0, P)]:
        word("Credits", 555 + offset, 322 + offset, 643, 173, ink, 2)
    word("EX", 951, 251, 130, 81, Y, 3)
    txt("F R U M S", 638, 466, 34, P, 5)
    rect(160, 587, 1120, 679, "#0a0b29")
    txt(cn.get(key, ""), 640, 633, 27, P, 4)
    pic = im.crop((160, 0, 1120, H))
    canvas("#02030a")
    shift = [217, 98, -42, -20, 11, 4, -2, 0][min(n, 7)]
    im.paste(pic, (160, shift))
    im.paste(pic, (160, shift - 720 if shift > 0 else shift + 720))
    if n < 4:
        y = shift % 720
        rect(160, y - 17, 1120, y + 14, "#070712")
        rect(160, y + 12, 1120, y + 15, "#959391")
    if n < 41:
        osd()
    return [16, 10, 7, 4, 2, 1, 0][min(n, 6)]


def weather():
    gold = "#ffdc64"
    ice = "#a6ffeb"
    cream = "#fff6dc"
    blue = "#122779"
    ink = "#080e44"
    obs = t > 166
    cover = t < 16.26 or 166 < t < 173.3
    if cover:
        if obs:
            runway(t - 166.26)
        else:
            city(t - 5.36, 0)
        rect(160, 0, 1120, 140, ink)
        rect(160, 517, 1120, 720, ink)
        s = "LOGAN" if t >= 170.7 else "BOSTON" if t >= 11.06 else "EASTERN MA"
        raster(s, 640, 234, 13 if len(s) > 7 else 21, 17, cream, 0.5)
        raster(
            "7 PM OBSERVATIONS" if obs else "THU OCT 22   7:21 PM",
            640,
            385,
            6,
            6,
            gold,
            0.5,
        )
        for j, c in enumerate(["#df5048", "#fd9334", gold]):
            rect(160, 517 + j * 9, 1120, 525 + j * 9, c)
    else:
        canvas(blue)
        rect(160, 0, 1120, 140, ink)
        if obs:
            raster("BOSTON / LOGAN", 640, 179, 8, 8, gold, 0.5)
            for j, (stamp, s, v) in enumerate(
                [
                    (173.3, "TEMPERATURE", "68°F"),
                    (175.64, "DEW POINT", "47°F"),
                    (176.98, "HUMIDITY", "46%"),
                    (180, "WIND", "SW 13 MPH"),
                    (183.18, "PRESSURE", "29.99 ↑"),
                ]
            ):
                y = 272 + j * 61
                c = gold if key == stamp else cream
                raster(s, 261, y, 5, 6, c)
                if t >= stamp:
                    raster(v, 1019, y, 5, 6, c, 1)
                else:
                    rect(991, y + 35, 1019, y + 40, ice)
        else:
            rain = t < 30
            sun = 30 <= t < 38.88
            sat = t >= 44.75
            title = (
                "TONIGHT"
                if rain
                else "FRIDAY"
                if sun
                else "SATURDAY"
                if sat
                else "FRIDAY NIGHT"
            )
            raster(title, 640, 184, 10, 10, gold, 0.5)
            # Coarse mosaic art on an independent 40 x 36 tile grid.
            for j in range(36):
                for i in range(40):
                    x = i - 18
                    y = j - 13
                    c = None
                    if sun or sat:
                        r = hypot(x, y)
                        a = atan2(y, x)
                        if r < 8 or 10 < r < 13 and cos(12 * a) > 0.6:
                            c = gold
                    else:
                        if hypot(x, y) < 11 and hypot(x - 5, y + 4) > 10:
                            c = gold
                        for u, v in [(4, 7), (31, 3), (34, 14), (9, 27)]:
                            if abs(i - u) + abs(j - v) <= 1:
                                c = ice
                    if rain or sat:
                        for dy, col in [(2, "#5783c5"), (0, cream)]:
                            if (
                                any(
                                    hypot(i - a, j - b - dy) < r
                                    for a, b, r in [
                                        (10, 20, 5),
                                        (17, 17, 8),
                                        (25, 19, 6),
                                        (31, 21, 4),
                                    ]
                                )
                                or 10 <= i <= 31
                                and 20 <= j - dy <= 24
                            ):
                                c = col
                        if (
                            rain
                            and 28 <= j <= 34
                            and 4 < i < 34
                            and (i + j // 2) % 6 == 0
                            and (j - int(t * 13)) % 7 < 4
                        ):
                            c = ice
                    if c:
                        rect(240 + i * 8, 290 + j * 8, 247 + i * 8, 297 + j * 8, c)
            rows = (
                ["ISOLATED", "SHOWERS", "LOW 40S", "W 10-15 MPH", "RAIN 20%"]
                if rain
                else ["SUNNY", "HIGH 50-54°F", "NW 10-15 MPH", "GUSTS 25 MPH"]
                if sun
                else ["PARTLY", "CLOUDY"]
                if sat
                else ["MOSTLY CLEAR", "LOW 35°F", "N 10-15 MPH"]
            )
            active = (
                (
                    [0, 1]
                    if t < 21.78
                    else [2]
                    if t < 23.46
                    else [3]
                    if t < 27.99
                    else [4]
                )
                if rain
                else ([0, 1] if t < 33.85 else [2, 3])
                if sun
                else [0, 1]
                if sat
                else [0]
                if t < 40.73
                else [1]
                if t < 42.23
                else [2]
            )
            for j, s in enumerate(rows):
                raster(
                    s,
                    603,
                    300 + int((5 - len(rows)) * 26) + j * 55,
                    6,
                    6,
                    gold if j in active else cream,
                )
    raster("22", 299, 47, 10, 10, gold, 0.5)
    raster("OBSERVATIONS" if obs else "LOCAL WEATHER", 723, 54, 8, 8, cream, 0.5)
    for j, c in enumerate(["#da4540", "#ff9136", gold]):
        rect(160, 131 + j * 8, 1120, 138 + j * 8, c)
    if not cover:
        rect(160, 585, 1120, 720, ink)
        rect(160, 585, 1120, 590, ice)
    else:
        raster("MASSACHUSETTS", 640, 566, 5, 4, ice, 0.5)
    txt(cn.get(key, ""), 640, 639, 27, cream, 4)
    pic = im.crop((160, 0, 1120, 720))
    soft = pic.filter(ImageFilter.GaussianBlur(2.2))
    pic = Image.blend(pic, soft, 0.48)
    canvas("#02030a")
    im.paste(pic, (160, 0))


def stutter():
    # LRC repetitions trigger their own field changes, even on identical syllables.
    raw = lyrics[key]
    a = t - key
    level = exp(-17 * a)
    gen = random.Random(ki * 97)
    if 46.01 <= t < 48.27 or 187.04 <= t < 187.75:
        canvas()
        s = raw.upper().strip("-.")
        count = raw.count("-") + max(0, len(s) - 8)
        for j in range(1 + min(count, 10)):
            word(s, 604 + 9 * j, 97 + 50 * j, 1050, 91, B if j % 2 else "#684fc4")
        rect(0, 224, W, 500, N)
        w = 686 if t < 49 else 1080 - round(236 * aperture(t))
        word(s, 643, 369, w, 211, R)
        word(s, 627, 355, w, 211, P)
        if count and t < 49:
            for j in range(min(10, count)):
                rect(990 + j * 22, 254, 1000 + j * 22, 462, A if j % 2 else R)
    else:
        m = re.search(r"\(x(\d+)\)", raw)
        repeat = int(m[1]) if m else 1
        if m or raw == "F" or "↓" in raw or "↑" in raw:
            s = re.sub(r"\s*\(x\d+\)|↓|↑", "", raw).upper()
            n = repeat if m else 1 + ki % 5
            canvas()
            w = min(1120, 360 * len(s))
            x = 640 + gen.randrange(-44, 45)
            y = 360 + gen.randrange(-41, 42)
            for j in range(n + 1):
                word(
                    s,
                    640 + (j - n) * 61,
                    72 + j * 100,
                    1230,
                    92,
                    B if j % 2 else "#5042b8",
                )
            rect(0, y - 125, W, y + 126, N)
            word(s, x - 12, y + 7, w, 203, A)
            word(s, x + 13, y - 5, w, 203, R)
            word(s, x, y, w, 203, P)
            for j in range(n):
                rect(71 + 34 * j, 650, 93 + 34 * j, 672, R)
    # Retain one band of the preceding syllable during the first two video fields.
    if a < 0.061 and ki and t - keys[ki - 1] < 0.4:
        prev = lyrics[keys[ki - 1]].split(" (")[0].strip("↓↑-.").upper()
        if prev:
            yy = gen.choice([181, 492])
            rect(0, yy, W, yy + 44, N)
            word(
                prev, gen.randrange(360, 920), yy + 22, min(700, 99 * len(prev)), 38, A
            )
    for j in range(2 + int(6 * level)):
        y = gen.randrange(145, 566)
        h = gen.randrange(3, 28)
        dx = int(gen.randrange(-168, 169) * (0.25 + level))
        band = im.crop((0, y, W, y + h))
        im.paste(band, (dx, y))
        im.paste(band, (dx - W if dx > 0 else dx + W, y))
    return 2 + int(10 * level)


def tunnel(u, mode=0):
    canvas()
    cx = 640 + 186 * sin(u * 0.66)
    cy = 360 + 73 * cos(u * 1.1)
    prev = None
    for j in reversed(range(38)):
        z = j + 1 - u * 179 / 60 % 1
        r = 1210 / (z + 0.48)
        a = 0.4 * sin(z * 0.16 + u) + u * 0.32
        xx = cx + 125 * sin(z * 0.18 + u)
        yy = cy + 94 * cos(z * 0.16 + u * 0.8)
        p = []
        for i in range(24):
            v = a + i * pi / 12
            d = r * (1 + 0.21 * audio[idx, i] if mode else 1)
            p.append((xx + d * cos(v), yy + d * sin(v)))
        col = ([R, V, P, Y] if mode else [A, B, V, B])[j % 4]
        line(p + [p[0]], col, 1 + int(r / 215))
        if prev:
            for i in range(0, 24, 2):
                line((prev[i], p[i]), D if not mode else R, 2)
        prev = p
    eye(xx, yy, min(240, r * 0.23), P)


def hills(u):
    canvas()
    g = random.Random(51)
    for j in range(620):
        dot(
            g.randrange(W),
            g.randrange(417),
            g.choice([0.5, 1, 1.5]),
            [P, V, D, B][j % 4],
        )
    x = 640 + 180 * sin(0.4 * u)
    r = 152 + 22 * low
    dot(x, 286, r, R)
    for j in range(17):
        rect(x - 200, 245 + j * 12, x + 200, 246 + j * 12 + j * 0.39, N)
    for j in reversed(range(39)):
        z = j + 1 - u * 2 % 1
        y = 282 + 3300 / (z + 6)
        p = []
        for i in range(-4, 70):
            v = i / 64
            h = (
                (0.6 + 0.4 * cos(10 * v + z * 0.17 + u))
                * (0.65 + 0.35 * sin(21 * v + u - z * 0.21))
                * (90 + 200 * abs(v - 0.5))
            )
            p.append((i * 20, y - h - 38 * audio[idx, i % 36] * abs(v - 0.5)))
        dr.polygon(p + [(1400, 930), (-100, 930)], N)
        line(p, A if j % 5 == 0 else B if j % 3 else V, 2)


def logo(u):
    canvas()
    for j in range(27):
        a = u * 0.77 + j * pi / 27
        r = 248
        v = cos(u * 0.74 + j * 0.085)
        p = []
        for i in range(101):
            b = i * pi / 50
            x = r * cos(b)
            y = r * sin(b) * v
            p.append((640 + x * cos(a) - y * sin(a), 330 + y * cos(a) + x * sin(a)))
        line(p, [B, V, A][j % 3], 2)
    dot(640, 330, 142, N)
    eye(640, 330, 132, Y)
    txt("P U B L I C    T E L E V I S I O N", 640, 637, 21)


def typecut(u, rev=False):
    s = re.sub(r"\s*\(x\d+\)|↓", "", lyrics[key]).strip()
    a = int(u * 179 / 240)
    bg, c, ink = [(B, P, Y), (N, R, P), ("#421848", P, A), (R, N, P), (N, A, B)][
        (a + (2 if rev else 0)) % 5
    ]
    canvas(bg)
    if "you" in s.lower() or "like" in s.lower():
        for i in range(5):
            for j in range(3):
                eye(132 + 254 * i, 120 + j * 240, 110 if not rev else 85, ink, bg)
        rect(0, 245, W, 475, bg)
        word(s, 640, 357, 1120, 167, c, 2)
        return
    if rev or a % 3 == 1:
        for j in range(-1, 7):
            x = 640 + (-1) ** j * (u * 230 % 520 - 260)
            word("PROGRAM" if rev else "POSSIBLE", x, 63 + j * 121, 1790, 105, ink)
        rect(0, 182, W, 540, bg)
    else:
        for j in range(24):
            r = (j + beat % 1) * 46
            ring(640, 360, r, ink, 2 if j % 4 else 7)
        rect(0, 160, W, 558, bg)
    w = min(1150, 300 * len(s))
    word(s.upper(), 640, 356, w, 260 + int((pulse) * 41), c)
    txt("%04d   /   %02d" % (ki, round((t - key) * 100)), 640, 509, 18, c)


def corp(u):
    canvas(N if u < 10 else "#370d24")
    z = u * 1.8
    cx = 640 + 280 * sin(z * 0.49)
    cy = 330 + 110 * cos(z * 0.64)
    for i in range(-14, 15):
        x = cx + i * 95
        line((x, 0, cx, cy, x, 720), D if u < 10 else "#84253d", 2)
    for j in range(22):
        r = ((j + beat % 1) / 22) ** 2
        w = 929 * r
        h = 561 * r
        dr.rectangle(
            (cx - w, cy - h, cx + w, cy + h), outline=B if u < 10 else R, width=3
        )
    s = lyrics[key].split(" ")[0].strip("↓↑").upper()
    n = 3 if u < 5.3 else 5 if u < 10.7 else 7 if u < 16 else 9
    for j in range(n):
        h = 594 // n
        w = min(1170, len(s) * h * 1.34)
        x = 640 + (1160 - w) * 0.5 * sin(beat * 2 + j * 0.7)
        word(
            s, x, 65 + (j + 0.5) * h, w, h - 8, P if j == ki % n else A if u < 10 else R
        )


def seal(u):
    canvas("#121548")
    r = 225
    for i in range(3):
        pts = []
        for j in range(1201):
            a = j * pi / 600
            d = r + 41 * cos(a * 32 + u * 2 + i * 0.6) + 22 * cos(a * 7 - u)
            pts.append((640 + d * cos(a), 337 + d * sin(a)))
        line(pts, [Y, R, P][i], 2)
    for i in range(15):
        ring(640, 337, 117 + i * 4, Y, 1)
    eye(640, 337, 105, Y)
    rect(0, 575, W, 720, N)
    word(
        lyrics[key].split(" (")[0], 640, 631, min(1030, 52 * len(lyrics[key])), 66, P, 2
    )


def signal(u):
    canvas()
    for j in reversed(range(50)):
        a = audio[max(0, idx - j * 2)]
        p = [
            (64 + 1152 * i / (len(a) - 1), 660 - j * 11 - 105 * v)
            for i, v in enumerate(a)
        ]
        dr.polygon(p + [(1216, 720), (64, 720)], N)
        line(p, A if j % 6 == 0 else B, 2)
    if u < 5:
        word("ELSEWHERE" if t > 180 else "HIGH", 640, 340, 1120, 156, P)


def titles(u):
    city(u, 2)
    rect(0, 0, W, 720, N) if u > 15 else None
    for j, c in [(16, B), (8, R), (0, P)]:
        word("Credits", 530 + j, 334 + j, 913, 216, c, 2)
    word("EX", 1104, 253, 175, 103, Y, 3)
    txt("F  R  U  M  S", 636, 503, 31, P, 3)


# Character ROM for the music ident. Each cell is eight dots across.
marks = [
    (126, 126, 102, 126, 102, 102, 102, 102, 230, 238, 204),
    (124, 126, 102, 126, 96, 96, 96, 96, 224, 224, 192),
    (0, 0, 0, 0, 24, 24, 0, 0, 0, 0, 0),
    (0, 0, 24, 24, 126, 126, 24, 24, 0, 126, 126),
    (0, 0, 0, 50, 126, 76, 50, 126, 76, 0, 0),
    (60, 102, 102, 102, 102, 102, 36, 36, 102, 102, 0),
]


@lru_cache(None)
def stamp(k):
    return Image.fromarray(
        np.unpackbits(np.array(marks[k], dtype="uint8")[:, None], axis=1) * 255
    )


def ident():
    u = (t - 48.27) * 179 / 60
    step = int(u)
    phase = step // 2
    shape = [2, 3, 2, 4, 3, 5, 4, 2, 3, 4, 5, 3][phase % 12]
    plate = Image.new("L", (320, 180))
    q = ImageDraw.Draw(plate)
    q.text((51, 10), "Credits EX", font=face(6, 10), fill=230)
    q.text((269, 169), "Frums", font=face(6, 10), anchor="rs", fill=230)
    for row, width in enumerate([4, 12, 16, 16, 20, 20, 16, 16, 12, 4]):
        y = 23 + 14 * row
        inner = [0, 0, 0, 4, 8, 8, 4, 0, 0, 0][row]
        if step >= 24:
            width = [0, 0, 10, 16, 20, 20, 16, 10, 0, 0][row]
            inner = [0, 0, 0, 10, 16, 16, 10, 0, 0, 0][row]
        if step < 1 and abs(4.5 - row) > 1 + 5 * u:
            continue
        for col in range(width):
            x = 160 + 8 * col - 4 * width
            k = int((col >= width // 2) ^ (row >= 5) ^ (step % 2 == 1))
            if abs(2 * col + 1 - width) < inner:
                if step >= 24:
                    continue
                k = shape
            plate.paste(stamp(k), (x, y))
    if step >= 24:
        r = 20 if step != 27 else 14
        q.ellipse((160 - r, 90 - r, 160 + r, 90 + r), fill=244)
        q.ellipse((147, 77, 173, 103), fill=0)
        q.ellipse((149, 80, 155, 86), fill=255)
    if 12 <= step < 24:
        for s in (-1, 1):
            for y in range(28, 152, 2):
                x = 160 + s * (105 - int(((y - 90) / 16) ** 2) * 2)
                for j in range(3 + int(6 * low)):
                    q.point((x + s * (j * 2 + y // 2 % 2), y), fill=167)
    if step >= 30:
        for i in range(0, 180, 2):
            if (i % 14) < (u - 30) * 7:
                q.line((0, i, 320, i), 0)
    # Local phosphor bleed with red trailing vertically and blue to the right.
    base = plate.resize((640, 360), 0).filter(ImageFilter.GaussianBlur(0.62))
    glow = base.filter(ImageFilter.GaussianBlur(3.2))
    a = np.asarray(base, dtype="f") * 0.97 + np.asarray(glow) * 0.39
    rgb = np.stack([np.roll(a, (1, -1), (0, 1)), a, np.roll(a, 1, 1)], axis=2)
    canvas(Image.fromarray(rgb.clip(0, 255).astype("uint8")).resize((W, H), 2))


fonts.append("Supplemental/Georgia.ttf")


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def signoff():
    # Two title cards share the same waterfront, as if keyed onto one tape.
    city(8 + (t - 262.79) * 0.47, 0)
    canvas(Image.blend(im, Image.new("RGB", im.size, "#0d082d"), 0.47))
    back = im.copy()
    cream = "#fff4d9"
    gold = "#ffcb76"

    def typeface(s, x, y, w, h, f=7, c=cream):
        for j, col in [(5, "#08051b"), (0, c)]:
            word(s, x + j, y + j, w, h, col, f)

    def bands(y):
        for j, col in enumerate(["#ed6349", "#ff9943", gold]):
            for x in [354, 749]:
                rect(x, y + 8 * j, x + 177, y + 8 * j + 4, col)

    bands(119)
    typeface("22", 640, 125, 138, 80, 6, gold)
    matt = im.copy()
    typeface("Credits", 582, 320, 526, 144, 2)
    typeface("EX", 935, 277, 127, 68, 6, gold)
    typeface("by Frums", 640, 467, 266, 54, 2)
    title = im.copy()
    canvas(matt)
    for y, role, name, w in [
        (232, "Music by", "Frums", 338),
        (397, "Pictures by", "GPT 6.3 Astra", 640),
    ]:
        typeface(role, 640, y, 174 if y == 232 else 211, 36, 2, gold)
        typeface(name, 640, y + 78, w, 74 if y == 232 else 65)
    names = im.copy()
    canvas(matt)
    typeface("Good night", 640, 326, 678, 130, 2)
    typeface("Thank you for watching", 640, 461, 526, 41, 7, gold)
    sign = im.copy()
    pic = Image.blend(title, names, ease((t - 266.35) / 0.79))
    pic = Image.blend(pic, sign, ease((t - 270.96) / 0.88))
    pic = pic.crop((160, 0, 1120, 720)).resize((614, 432), 2).resize((960, 720), 2)
    canvas("#000000")
    im.paste(pic, (160, 0))
    if idx < 8257:
        return
    # Brightness concentrates in the centre as the two deflection axes decay.
    v = ease((idx - 8257) / 4)
    h = ease((idx - 8262) / 4)
    w = round(478 * (1 - h) ** 1.25 + 2)
    half = round(358 * (1 - v) ** 1.35 + 2)
    canvas("#000000")
    im.paste(pic.resize((2 * w, 2 * half), 2), (640 - w, 360 - half))
    if h >= 1:
        canvas("black")
    if v < 0.03:
        return
    yy, xx = np.ogrid[-360:360, -640:640]
    xx = xx.astype("f")
    yy = yy.astype("f")
    tail = max(idx - 8266, 0) / F
    power = exp(-tail * 2.13) * (1 - ease((tail - 1.5) / 0.65))
    if power < 0.001:
        canvas("#000000")
        return
    energy = (
        (v**3)
        * power
        * (
            1
            + 0.65 * exp(-((idx - 8261) ** 2))
            + 0.85 * exp(-((idx - 8266) ** 2) / 1.4)
        )
    )
    beam = np.exp(-((xx / (w * 0.94 + 3)).clip(-5, 5) ** 8)) * (
        0.56 + 0.44 * np.exp(-((xx / (w * 0.6 + 2)) ** 2))
    )
    line = (
        np.exp(-((yy / 2.55) ** 2)) * 290
        + np.exp(-((yy / 11) ** 2)) * 71
        + np.exp(-((yy / 38) ** 2)) * 16
    ) * beam
    rr = xx * xx + yy * yy
    radius = 2.4 + 5 * power
    spot = h * (
        400 * np.exp(-rr / radius**2)
        + 145 * np.exp(-rr / 440)
        + 44 * np.exp(-rr / 3900)
    )
    glow = energy * (line * (1 - h) + spot)
    canvas(
        Image.fromarray(
            (np.asarray(im) + glow[:, :, None] * np.array([0.84, 1, 0.98], dtype="f"))
            .clip(0, 255)
            .astype("uint8")
        )
    )


def aperture(t):
    # 1 = broadcast, 0 = full raster. Keep centre composition at native scale.
    beat_seconds = 60 / 179

    def travel(start, beats):
        x = clamp((t - start) / (beats * beat_seconds))
        return x**3 * (10 - 15 * x + 6 * x * x)

    if t < 100:
        return 1 - travel(46.01, 3)
    if t < 200:
        return travel(166.26 - 3 * beat_seconds, 3) - travel(187.04, 2)
    return travel(262.79 - 4 * beat_seconds, 4)


def scene(i, hold=False):
    global idx, t, beat, low, pulse, key, ki
    idx = i
    t = i / F
    beat = t * 179 / 60
    low = float(audio[i, :6].mean())
    pulse = exp(-5 * (beat % 1))
    ki = bisect_right(keys, t + 0.00001) - 1
    key = keys[ki]
    damage = 0
    fade = 1
    if i < 161:
        snow(i)
        fade = 0.12 + 0.88 * clamp(t / 1.8)
    elif t < 8.033:
        damage = tune(i)
    elif t < 46.01 or 166.26 <= t < 187.04:
        weather()
    elif t < 48.27 or 187.04 <= t < 187.75:
        signal(0)
        damage = 20
    elif t < 58.99:
        ident()
    elif t < 69.72:
        hills(t - 59)
    elif t < 79.78:
        tunnel(t - 70)
        damage = int(10 * pulse)
    elif t < 101.73:
        typecut(t - 79.78)
        damage = int(6 * pulse)
    elif t < 123.42:
        corp(t - 101.73)
        damage = int(10 * pulse)
    elif t < 125.92:
        bars()
        damage = 32
    elif t < 134.92:
        signal(6)
        eye(640, 337, 80 + 100 * low, Y)
    elif t < 144.8:
        seal(t)
    elif t < 164.92:
        u = t - 144.8
        j = int(u * 179 / 120) % 5
        if j == 0:
            tunnel(u, 1)
        elif j == 1:
            corp(u)
        elif j == 2:
            city(u, 1)
        elif j == 3:
            hills(u)
        else:
            logo(u)
        s = lyrics[key].split(" (")[0].strip("↓↑")
        w = min(1070, len(s) * 84)
        rect(610 - w / 2, 273, 670 + w / 2, 447, N)
        word(s, 640, 360, w, 120, P, 2)
        damage = int(10 * pulse)
    elif t < 166.26:
        canvas(B)
        eye(640, 360, 400, P, B)
        damage = 14
    elif t < 197.1:
        hills(t - 183)
    elif t < 202.46:
        signal(6)
    elif t < 208.54:
        tunnel(t - 201, 1)
    elif t < 230:
        typecut(t - 208.54, True)
        damage = int(8 * pulse)
    elif t < 234.63:
        canvas()
        eye(640, 360, 65 + 110 * low, R)
        fade = clamp((t - 230) * 2)
    elif t < 245.36:
        city(t - 235, 1)
        txt("L A S T    T R A N S M I S S I O N", 640, 625, 22)
    elif t < 255.08:
        canvas(B)
        eye(640, 242, 225, P, B)
        word(lyrics[key], 640, 477, 1088, 76, P, 2)
        txt(cn.get(key, ""), 640, 587, 30, Y, 4)
    elif t < 257.43:
        canvas()
        word("YOU", 640, 360, 1050, 470, R)
        eye(638, 360, 110 + 32 * low, P, N)
        damage = int(18 * exp(255.08 - t))
    elif t < 262.79:
        tunnel(t - 257)
    else:
        signoff()
        if t >= 278.1:
            return bytes(W * H * 3)
    if (
        46.01 <= t < 48.27
        or 79.78 <= t < 123.42
        or 144.8 <= t < 164.92
        or 187.04 <= t < 187.75
        or 208.54 <= t < 230
    ):
        damage = stutter()
    if 164.92 <= t < 165.92:
        word(lyrics[key], 640, 607, 280, 60, P)
    return im.copy() if hold else (damage, fade)


# Cue, duration in frames, transition. Beat at 179 BPM is about ten frames.
CUTS = [
    (8.033, 10, "mix"),
    (16.26, 9, "roll"),
    (30, 8, "roll"),
    (38.88, 8, "roll"),
    (44.75, 6, "roll"),
    (46.01, 5, "break"),
    (48.27, 8, "break"),
    (58.99, 18, "rise"),
    (69.72, 20, "mix"),
    (79.78, 4, "break"),
    (101.73, 5, "break"),
    (123.42, 8, "break"),
    (125.92, 10, "break"),
    (134.92, 12, "mix"),
    (144.8, 5, "break"),
    (164.92, 6, "break"),
    (166.26, 9, "roll"),
    (173.3, 9, "roll"),
    (187.04, 4, "break"),
    (187.75, 9, "break"),
    (197.1, 18, "mix"),
    (202.46, 16, "mix"),
    (208.54, 4, "break"),
    (234.63, 24, "mix"),
    (245.36, 14, "mix"),
    (255.08, 3, "break"),
    (257.43, 12, "mix"),
    (262.79, 24, "mix"),
]


@lru_cache(2)
def held(i):
    return scene(i, True)


def frame(i):
    if i >= ceil(278.1 * F):
        return bytes(W * H * 3)
    active = None
    for cue, length, kind in CUTS:
        start = ceil(cue * F)
        if 0 <= i - start < length:
            active = (cue, start, length, kind)
            break
    if active:
        cue, start, length, kind = active
        previous = held(start - 1)
    damage, fade = scene(i)
    if active:
        z = (i - start + 1) / length
        if kind == "mix":
            # Continue the outgoing motion through the overlap on long dissolves.
            new = im.copy()
            if cue == 69.72:
                hills(t - 59)
                previous = im.copy()
            if cue == 197.1:
                hills(t - 183)
                previous = im.copy()
            if cue == 202.46:
                signal(6)
                previous = im.copy()
            if cue == 234.63:
                canvas()
                eye(640, 360, 65 + 110 * low, R)
                previous = im.copy()
            if cue == 245.36:
                city(t - 235, 1)
                txt("L A S T    T R A N S M I S S I O N", 640, 625, 22)
                previous = im.copy()
            if cue == 262.79:
                tunnel(t - 257)
                previous = im.copy()
            canvas(Image.blend(previous, new, ease(z)))
        elif kind == "rise":
            fade *= ease(z)
        else:
            # Scan-line replacement with staggered dropout. Same timing for all chunks.
            rng = random.Random(start)
            rows = np.arange(H)
            mix = rows / H
            if kind == "break":
                mix = 0.22 * mix + 0.78 * np.repeat(
                    [rng.random() for _ in range(90)], 8
                )
            a = np.clip((z - 0.62 * mix) / 0.38, 0, 1)
            a = a * a * (3 - 2 * a)
            m = Image.fromarray((255 * a).astype("uint8")[:, None]).resize((W, H), 0)
            canvas(Image.composite(im, previous, m))
            if kind == "break":
                damage = min(22, round(damage * z + 9 * sin(pi * z)))
    if 229.74 < t < 230:
        fade *= 1 - ease((t - 229.74) / 0.26)
    if 58.79 < t < 58.99:
        fade *= 1 - ease((t - 58.79) / 0.20)
    if damage:
        g = random.Random(i)
        for j in range(damage * 2):
            x = g.randrange(W)
            y = g.randrange(H)
            rect(x, y, x + g.randrange(130), y + g.randrange(3), g.choice([N, P, R, A]))
    tube(
        im.tobytes(),
        out,
        i * 76543,
        damage,
        int(256 * fade),
        round(1024 * aperture(t)),
        round(1024 * aperture(t)) if t < 275.36 else 0,
    )
    return out.raw


def part(j):
    start = j * 450
    end = min(start + 450, len(audio))
    path = TMP / f"{j:02}.mp4"
    p = sp.Popen(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "1280x720",
            "-r",
            "30",
            "-i",
            "-",
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-crf",
            "19",
            "-preset",
            "veryfast",
            str(path),
        ],
        stdin=sp.PIPE,
    )
    for i in range(start, end):
        p.stdin.write(frame(i))
    p.stdin.close()
    assert p.wait() == 0
    print(j, flush=True)
    return path


if __name__ == "__main__":
    import multiprocessing as mp

    rt.compile_filter(ROOT / "tube.c", LIB)
    analyse()
    init()
    if "preview" in sys.argv:
        sheet = Image.new("RGB", (1440, 1620))
        for j, s in enumerate(
            [
                1,
                4,
                6,
                13,
                18,
                32,
                46.5,
                50,
                65,
                77,
                82,
                88,
                103,
                121,
                130,
                140,
                152,
                169,
                194,
                211,
                249,
                255.2,
                265,
                271,
            ]
        ):
            sheet.paste(
                Image.frombytes("RGB", (W, H), frame(round(s * F))).resize((360, 203)),
                (j % 4 * 360, j // 4 * 203),
            )
        sheet.crop((0, 0, 1440, 1218)).save(TMP / "preview.jpg", quality=94)
        sys.exit()
    with mp.Pool(int(os.getenv("CH22_JOBS", "4")), init) as pool:
        paths = pool.map(part, range(ceil(len(audio) / 450)), 1)
    (TMP / "list").write_text("".join(f"file '{p.name}'\n" for p in paths))
    sp.check_call(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(TMP / "list"),
            "-i",
            str(track),
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-map_metadata",
            "-1",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "320k",
            "-movflags",
            "+faststart",
            str(rt.OUT / (ROOT.name + ".mp4")),
        ]
    )
