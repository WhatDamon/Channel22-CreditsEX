# Channel 22 · Frums — Credits EX

一支用 Python 和 C 绘制的复古电视风 MV。从雪花屏调到 22 频道，天气播报逐渐碎裂成音符和字幕，最后在波士顿夜景中收播。

![Channel 22 封面](covers/Credits-EX-16x9.jpg)

项目提供一次出版、微调最终版和两种比例的封面。视频为 1280 × 720、30 fps。

> **光敏警告**　两版均含强烈闪烁和快速变化的高对比度图案。最终版片头有 12 秒中英文警告。视频未经专业光敏风险检测。

## 快速开始

准备 Python 3.13、GCC 或 Clang，以及支持 libx264 和 AAC 的 FFmpeg（含 ffprobe）。macOS 和 Linux 已验证渲染流程。Windows 原生渲染尚未完整验证，可使用 WSL。

在项目根目录安装依赖并检查字体。只生成封面时，无需音乐和歌词。

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 run.py fonts
python3 run.py covers
```

渲染 MV 前，按[素材准备指引](assets/README.md)自行准备 [Frums《Credits EX》](https://music.163.com/#/song?id=405372425) 的音频和同步歌词，分别放入 `assets/song.mp3` 和 `assets/cues.lrc`。歌词可用 [163MusicLyrics](https://github.com/jitwxs/163MusicLyrics/releases) 获取。也可用 `CH22_AUDIO` 和 `CH22_LRC` 指定本地文件。

```sh
python3 run.py check    # 检查素材和字体
python3 run.py preview  # 抽帧预览两版画面
python3 run.py final    # 生成 build/final-PSE.mp4
```

`python3 run.py first` 单独渲染一次出版，`python3 run.py all` 生成两版视频和封面。输出默认写入 `build/`，可用 `CH22_OUT` 更改目录，用 `CH22_JOBS` 设置并行进程数。

## 字体

程序自动查找 `fonts/` 和系统字体目录，也可通过 `CH22_FONT_DIR` 添加搜索路径。缺少原版字体时，可安装 Liberation 和 Noto Sans CJK。Debian 用户可运行 `sudo apt install fonts-liberation fonts-noto-cjk`。字体替换可能改变排版，建议先看预览。

## 许可

本项目的原创代码、文档及封面中的原创部分以 [CC0 1.0 Universal](LICENSE) 发布。该声明仅适用于项目贡献者有权处置的部分，不涵盖第三方音乐、录音、歌词、译文、字体或软件依赖。仓库不附带音频、歌词、字体文件或渲染好的视频。

本项目使用 GPT 6.3 Astra 生成制作
