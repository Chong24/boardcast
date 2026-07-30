#!/usr/bin/env python3
"""
检测播客测试视频中"旧片头结束、正式内容开始"的时间点。
旧片头特征：黑屏 / 仅有 logo / 卡片滑入；正式内容特征：屏幕中下部出现标题、字幕、波形图等。
策略：每隔 sample_interval 秒抽一帧，计算画面下半区域（y=0.55h ~ 0.95h）的亮度标准差，
当该值首次显著高于前期基准并持续保持时，认为正式内容开始。
"""
import subprocess, os, math, json, sys
from pathlib import Path

FFMPEG = os.environ.get("FFMPEG", "/opt/homebrew/bin/ffmpeg")
FFPROBE = os.environ.get("FFPROBE", "/opt/homebrew/bin/ffprobe")


def video_duration(path: str) -> float:
    r = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "v:0",
         "-show_entries", "format=duration", "-of",
         "default=nw=1:nk=1", path],
        capture_output=True, text=True, check=True,
    )
    return float(r.stdout.strip())


def extract_frame(path: str, t: float, out: str) -> None:
    subprocess.run(
        [FFMPEG, "-y", "-ss", str(t), "-i", path,
         "-vframes", "1", "-q:v", "3", "-pix_fmt", "gray", out],
        capture_output=True, check=True,
    )


def std_of_bottom(path: str, y0_ratio=0.55, y1_ratio=0.95) -> float:
    # 用 ffprobe 读取灰度帧的像素统计信息（标准差）
    r = subprocess.run(
        [FFPROBE, "-v", "error", "-f", "lavfi",
         "movie={}[f0]".format(path),
         "-show_frames", "-of", "default=noprint_wrappers=1",
         "-select_streams", "v:0"],
        capture_output=True, text=True, check=False,
    )
    # 更简单：用 ffmpeg crop 底部区域后输出 signalstats
    r2 = subprocess.run(
        [FFMPEG, "-y", "-i", path,
         "-vf", "crop=w:h*{}:0:h*{},signalstats".format(
             y1_ratio - y0_ratio, y0_ratio),
         "-f", "null", "-"],
        capture_output=True, text=True, check=False,
    )
    for line in r2.stderr.splitlines():
        if "STD" in line:
            # 取 Y channel standard deviation
            parts = line.split()
            for p in parts:
                if p.startswith("STD"):
                    try:
                        return float(p.split("=")[1])
                    except Exception:
                        pass
    # fallback：读文件用 PIL
    try:
        from PIL import Image
        im = Image.open(path).convert("L")
        w, h = im.size
        crop = im.crop((0, int(h * y0_ratio), w, int(h * y1_ratio)))
        vals = list(crop.getdata())
        mean = sum(vals) / len(vals)
        var = sum((v - mean) ** 2 for v in vals) / len(vals)
        return math.sqrt(var)
    except Exception as e:
        raise RuntimeError(f"无法计算帧标准差: {path} ({e})")


def detect(path: str, sample_interval: float = 0.5, look_seconds: float = 10.0,
           min_run: int = 3,
           y0_ratio: float = 0.70,
           y1_ratio: float = 0.95) -> float:
    """
    找旧片头结束点：返回正式内容开始时间。
    正式内容判定：底部区域复杂度持续高于阈值（连续 min_run 帧）。
    这样可以避免把短暂的卡片/过渡动画误判为正式内容。
    """
    dur = video_duration(path)
    end = min(look_seconds, dur - 0.5)
    samples = []
    tmp_dir = Path("/tmp/content_detect")
    tmp_dir.mkdir(exist_ok=True)
    base = Path(path).stem
    t = 0.0
    while t <= end:
        out = tmp_dir / f"{base}_{t:.2f}.jpg"
        try:
            extract_frame(path, t, str(out))
            std = std_of_bottom(str(out), y0_ratio=y0_ratio, y1_ratio=y1_ratio)
            samples.append((t, std))
        except Exception as e:
            print(f"warn: sample {t}s failed: {e}", file=sys.stderr)
        t += sample_interval

    if len(samples) < min_run + 2:
        return 0.0

    # 自适应阈值：取前 3 个样本的均值 + k 倍标准差作为"旧片头"基准
    baseline = samples[:3]
    bmean = sum(s[1] for s in baseline) / len(baseline)
    bstd = math.sqrt(sum((s[1] - bmean) ** 2 for s in baseline) / len(baseline))
    threshold = bmean + max(6.0, 3.0 * bstd)

    # 找到第一个连续 min_run 个样本都超过阈值的点，且之后保持高位
    for i in range(len(samples) - min_run + 1):
        run = samples[i:i + min_run]
        if all(s[1] > threshold for s in run):
            # 额外检查：后续至少再保持 min_run 帧（避免误判）
            tail = samples[i + min_run:i + 2 * min_run]
            if len(tail) >= min_run and all(s[1] > threshold for s in tail):
                return run[0][0]
            if len(tail) < min_run:
                # 已接近搜索末尾，仍然返回
                return run[0][0]

    # 如果没找到，认为没有旧片头
    return 0.0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: detect_content_start.py <video.mp4> [video2.mp4 ...]")
        sys.exit(1)
    for p in sys.argv[1:]:
        t = detect(p)
        print(f"{p}\t{t:.2f}s")
