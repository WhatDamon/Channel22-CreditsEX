from pathlib import Path
import os, shutil, subprocess, sys
from PIL import ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("CH22_OUT", ROOT / "build")).resolve()

FALLBACK = dict(
    zip(
        [
            "Menlo",
            "Impact",
            "Georgia Italic",
            "Arial Black",
            "Arial Unicode",
            "Arial Bold",
            "Times New Roman Bold Italic",
            "Georgia",
        ],
        [
            "LiberationMono-Regular.ttf",
            "LiberationSans-Bold.ttf",
            "LiberationSerif-Italic.ttf",
            "LiberationSans-Bold.ttf",
            "NotoSansCJK-Regular.ttc",
            "LiberationSans-Bold.ttf",
            "LiberationSerif-BoldItalic.ttf",
            "LiberationSerif-Regular.ttf",
        ],
    )
)


from functools import lru_cache
import re

SONG = Path(os.getenv("CH22_AUDIO", ROOT / "assets/song.mp3")).expanduser().resolve()
CUES = Path(os.getenv("CH22_LRC", ROOT / "assets/cues.lrc")).expanduser().resolve()


def read_cues():
    lyrics, translations = {}, {}
    for row in CUES.read_text(encoding="utf-8-sig").splitlines():
        stamps = re.findall(r"\[(\d+):(\d+(?:\.\d+)?)\]", row)
        text = row.rsplit("]", 1)[-1].strip()
        if not stamps or not text:
            continue
        target = translations if re.search("[一-鿿]", text) else lyrics
        for minute, second in stamps:
            target[int(minute) * 60 + float(second)] = text
    if not lyrics:
        raise ValueError("未找到带时间戳的原文行，请检查 UTF-8 LRC 文件。")
    return lyrics, translations


ALIASES = {
    "Menlo": ["Menlo.ttc", "consola.ttf"],
    "Georgia Italic": ["georgiai.ttf"],
    "Arial Black": ["ariblk.ttf"],
    "Arial Unicode": ["arialuni.ttf", "msyh.ttc", "simsun.ttc"],
    "Arial Bold": ["arialbd.ttf"],
    "Times New Roman Bold Italic": ["timesbi.ttf"],
    "Georgia": ["georgia.ttf"],
}


def font_dirs():
    home = Path.home()
    yield [
        Path(p).expanduser()
        for p in os.getenv("CH22_FONT_DIR", "").split(os.pathsep)
        if p
    ] + [ROOT / "fonts"]
    if sys.platform == "darwin":
        yield [
            home / "Library/Fonts",
            Path("/Library/Fonts"),
            Path("/System/Library/Fonts"),
        ]
    elif sys.platform == "win32":
        yield [
            Path(os.getenv("LOCALAPPDATA", home / "AppData/Local"))
            / "Microsoft/Windows/Fonts",
            Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts",
        ]
    else:
        yield [
            Path(os.getenv("XDG_DATA_HOME", home / ".local/share")) / "fonts",
            home / ".fonts",
            *[
                Path(d) / "fonts"
                for d in os.getenv(
                    "XDG_DATA_DIRS", "/usr/local/share:/usr/share"
                ).split(":")
                if d
            ],
        ]


@lru_cache(None)
def font_index():
    groups = []
    for folders in font_dirs():
        files = {}
        for folder in folders:
            for base, dirs, names in os.walk(folder):
                dirs.sort()
                for name in sorted(names):
                    if name.lower().endswith((".ttc", ".ttf", ".otf")):
                        files.setdefault(name.casefold(), Path(base) / name)
        groups.append(files)
    return groups


@lru_cache(None)
def resolve(name):
    role = Path(name).stem
    candidates = (
        [] if os.getenv("CH22_OPEN") else [Path(name).name, *ALIASES.get(role, [])]
    )
    candidates.append(FALLBACK[role])
    if role == "Arial Unicode":
        candidates += ["NotoSansCJKsc-Regular.otf", "NotoSansSC-Regular.ttf"]
    for files in font_index():
        for item in candidates:
            path = files.get(item.casefold())
            if path:
                index = 2 if item == "NotoSansCJK-Regular.ttc" else 0
                try:
                    ImageFont.truetype(str(path), 16, index=index)
                except OSError:
                    continue
                return path, index
    raise FileNotFoundError(
        f"{role} 缺失，请安装 {FALLBACK[role]} 或指定 CH22_FONT_DIR"
    )


def load(name, size):
    path, index = resolve(name)
    return ImageFont.truetype(str(path), size, index=index)


def check_assets():
    missing = [str(p) for p in [SONG, CUES] if not p.is_file()]
    if missing:
        raise SystemExit("缺少素材，请参考 assets/README.md\n" + "\n".join(missing))
    if not shutil.which("ffmpeg"):
        raise SystemExit("未找到 ffmpeg")
    try:
        lyrics, cn = read_cues()
    except ValueError as exc:
        raise SystemExit(str(exc))
    if shutil.which("ffprobe"):
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=duration",
                "-of",
                "csv=p=0",
                str(SONG),
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode or not result.stdout.strip():
            raise SystemExit("音频无法读取，请提供 FFmpeg 可解码的本地文件。")
        if result.stdout.strip() != "N/A":
            duration = float(result.stdout.strip())
            print(f"音频 {duration:.2f} 秒")
            if abs(duration - 278.81) > 1:
                raise SystemExit("音频时长与 EX 版时间轴不符，请核对版本。")
    print(f"LRC 原文 {len(lyrics)} 个时间点，中文 {len(cn)} 个时间点")
    if len(lyrics) < 300 or max(lyrics) < 254:
        print("提示：这份 LRC 可能缺少碎音时间点，切字效果会变化。")
    if not cn:
        print("提示：没有中文翻译，将跳过译文。")


def compile_filter(src, target):
    cc = os.getenv("CC") or shutil.which("gcc") or shutil.which("clang") or "cc"
    opts = (
        ["-shared"]
        if os.name == "nt"
        else ["-dynamiclib" if sys.platform == "darwin" else "-shared", "-fPIC"]
    )
    subprocess.check_call([cc, "-O3", *opts, str(src), "-o", str(target), "-lm"])
