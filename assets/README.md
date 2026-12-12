# 准备歌曲和歌词

封面和字体检查无需素材。视频和抽帧需要自行准备音频及带时间戳的歌词。工程不会联网下载。

1. 打开[网易云音乐上的《Credits EX》— Frums](https://music.163.com/#/song?id=405372425)，确认时长约 4 分 39 秒。短版《Credits》的时间轴不适用。
2. 若账号和地区允许，在客户端使用歌曲的下载功能，从下载设置中查看保存位置。将有权使用且 FFmpeg 能读取的 MP3 放到 `assets/song.mp3`。若仅提供应用内离线缓存或加密文件，请另行取得可用音源。其他常规音频格式可用 `CH22_AUDIO` 指定原文件，无需改扩展名。
3. **获取同步歌词。** 可从 [163MusicLyrics 发布页](https://github.com/jitwxs/163MusicLyrics/releases) 下载工具，粘贴上面的歌曲链接，或选择网易云音乐并输入单曲 ID `405372425`。核对曲名后，选择带时间戳的原文，可选中文翻译。导出为 UTF-8 编码的 LRC，保存到 `assets/cues.lrc`。已有同步歌词可跳过下载。
4. 在工程根目录运行 `python3 run.py check`，然后用 `python3 run.py preview` 抽查。参考文件有 753 个原文时间点、26 个中文时间点。数量仅供比对。约 00:05.36 开始播报，01:19.78 开始密集切字，04:15.08 为尾句。请勿将 12 秒警告时长加进 LRC。

原文和可选译文分别占一行，译文与原文共用时间戳。只有原文也可以运行。示例仅演示格式。

```text
[00:05.360]Sample line
[00:05.360]示例字幕
```

## 使用已有的本地文件

将下方示例路径替换为音频和歌词的实际路径，在同一终端中运行检查和渲染命令。若已将两份文件放在默认位置，可跳过环境变量设置。

### macOS / Linux

```sh
export CH22_AUDIO="/path/to/song.mp3"
export CH22_LRC="/path/to/cues.lrc"
python3 run.py check
```

### Windows PowerShell

```powershell
$env:CH22_AUDIO = 'C:\path\to\song.mp3'
$env:CH22_LRC = 'C:\path\to\cues.lrc'
python run.py check
```
