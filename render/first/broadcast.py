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


def weather():
    second = t >= 166
    u = t - 166.26 if second else t - 5.36
    if 166 < t < 173.3:
        runway(u)
    elif t < 16.26 or 30 <= t < 38.88:
        city(u, 1 if second else 2 if t >= 30 else 0)
    else:
        radar(u)
    data = [
        (5, "EASTERN MA", "Forecast"),
        (11.06, "OCT 22    /    7:21 PM", "Boston"),
        (16.26, "TONIGHT    /    01", "Showers"),
        (21.78, "LOW    /    °F", "40s"),
        (23.46, "WEST    /    MPH", "10–15"),
        (27.99, "RAIN PROBABILITY", "20%"),
        (30, "FRIDAY    /    SUNNY", "50s"),
        (33.85, "NORTHWEST    /    MPH", "10–15"),
        (38.88, "FRIDAY NIGHT", "Clear"),
        (40.73, "LOW    /    °F", "35"),
        (42.23, "NORTH    /    MPH", "10–15"),
        (44.75, "SAT    /    PARTLY", "Cloudy"),
        (166, "OBSERVATIONS   /   7 PM", "Boston"),
        (170.7, "LOGAN AIRPORT", "Cloudy"),
        (173.30, "TEMPERATURE", "68°F"),
        (175.64, "DEW POINT", "47°F"),
        (176.98, "HUMIDITY", "46%"),
        (180, "SOUTHWEST    /    MPH", "13"),
        (183.18, "PRESSURE    /    IN HG", "29.99"),
    ]
    k, s, z = [p for p in data if p[0] <= t][-1]
    rect(76, 143, 425, 183, N)
    txt(s, 91, 163, 21, Y, 0, "lm")
    w = min(505, len(z) * 105)
    h = 133 if z[0].isalpha() else 205
    for j, c in [(7, N), (0, P)]:
        word(z, 78 + w / 2 + j, 214 + h / 2 + j, w, h, c, 2 if z[0].isalpha() else 1)
    rect(70, 588, 1210, 670, N)
    rect(70, 588, 80, 670, Y)
    txt(cn.get(key, ""), 102, 628, 26, P, 4, "lm")
    eye(1140, 629, 41, Y)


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


def frame(i):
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
    if t < 2.68:
        bars()
        damage = int(25 * exp(-2 * t))
        fade = clamp(t * 4)
    elif t < 5.36:
        titles(t)
    elif t < 46.01 or 166.26 <= t < 187.04:
        weather()
    elif t < 48.27 or 187.04 <= t < 187.75:
        signal(0)
        damage = 20
    elif t < 58.99:
        logo(t)
        fade = clamp((t - 48.27) * 1.8)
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
    elif t < 268.16:
        titles(t - 261)
    elif t < 275.42:
        city(t - 263)
        rect(0, 545, W, H, N)
        txt("MUSIC     /     FRUMS             PICTURE     /     CODEX", 640, 596, 21)
        txt("THANK YOU FOR WATCHING", 640, 651, 24, Y)
        fade = clamp((275.42 - t) * 0.6)
    else:
        canvas("#000000")
        r = clamp(1 - (t - 275.42) * 2)
        line((640 - 605 * r, 360, 640 + 605 * r, 360), P, 3)
        dot(640, 360, 4, P)
        fade = clamp((276.42 - t) * 1.6)
    if 5.36 <= t < 46.01 or 166.26 <= t < 187.04:
        rect(76, 65, 240, 107, Y)
        txt("WX  /  22", 158, 86, 21, N)
        txt("BOS   +   42°21′ N", 1197, 86, 18, P, 0, "rm")
    if 164.92 <= t < 165.92:
        word(lyrics[key], 640, 607, 280, 60, P)
    if damage:
        g = random.Random(i)
        for j in range(damage * 2):
            x = g.randrange(W)
            y = g.randrange(H)
            rect(x, y, x + g.randrange(130), y + g.randrange(3), g.choice([N, P, R, A]))
    tube(im.tobytes(), out, i * 76543, damage, int(256 * fade))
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
