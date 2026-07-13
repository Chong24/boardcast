"""视频合成模块：FFmpeg 合成播客风格竖屏视频。

画面分层（从下到上）：
  1. background.png   — 全屏模糊封面 + 暗色遮罩（静态）
  2. cover_square.png — 正方形圆角封面，居中偏上（静态，带发光）
  3. title.png        — 主标题 + 频道名（静态）
  4. 字幕 sub_XXX.png — 按时间段 overlay（动态切换）
  5. 波形帧 wave_XXX  — 30fps 柱状波形动画（动态）
  6. 进度条帧 prog_XXX — 进度填充 + 左右时间文字（动态）
"""
import json
import os
import subprocess
from typing import List

from config import VIDEO_WIDTH, VIDEO_HEIGHT
from services.cover_maker import (
    COVER_Y,
    SQUARE_SIZE,
    TITLE_Y,
    WAVEFORM_Y,
    format_time,
    make_blurred_background,
    make_square_cover,
    make_title_image,
    render_progress_frame,
    render_subtitles,
    render_waveform_frames,
)

FPS = 30


def _find_exec(name: str) -> str:
    for candidate in [f"/opt/homebrew/bin/{name}", name]:
        try:
            subprocess.run([candidate, "-version"], capture_output=True, check=True)
            return candidate
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue
    raise RuntimeError(f"未找到 {name}，请先安装：brew install ffmpeg")


def _get_audio_duration(audio_path: str) -> float:
    ffprobe = _find_exec("ffprobe")
    result = subprocess.run(
        [
            ffprobe, "-v", "quiet",
            "-print_format", "json",
            "-show_format", audio_path,
        ],
        capture_output=True, text=True, check=True,
    )
    return float(json.loads(result.stdout)["format"]["duration"])


def _render_progress_frames(duration: float, output_dir: str) -> List[str]:
    """预渲染进度条帧序列（含左右时间文字）。"""
    total_frames = int(duration * FPS)
    frame_dir = os.path.join(output_dir, "prog_frames")
    os.makedirs(frame_dir, exist_ok=True)

    bar_left = 80
    bar_right = VIDEO_WIDTH - 80
    bar_y = 30
    bar_h = 2
    time_y = 50
    paths = []

    from PIL import Image, ImageDraw, ImageFont
    from services.cover_maker import _resolve_font

    font = _resolve_font(24)

    for i in range(total_frames):
        t = i / FPS
        progress = t / duration

        img = Image.new("RGBA", (VIDEO_WIDTH, 100), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # 灰色背景条
        draw.rounded_rectangle(
            [(bar_left, bar_y), (bar_right, bar_y + bar_h)],
            radius=1,
            fill=(80, 80, 90, 255),
        )
        # 白色已播放进度
        fill_w = int((bar_right - bar_left) * progress)
        if fill_w > 0:
            draw.rounded_rectangle(
                [(bar_left, bar_y), (bar_left + fill_w, bar_y + bar_h)],
                radius=1,
                fill=(255, 255, 255, 255),
            )

        # 左侧当前时间
        cur_time = format_time(t)
        draw.text((bar_left - 4, time_y), cur_time, font=font,
                  fill=(200, 200, 210, 255), anchor="lt")

        # 右侧总时长（带负号，如 -XX:XX）
        remain = max(0.0, duration - t)
        remain_text = "-" + format_time(remain)
        bbox = draw.textbbox((0, 0), remain_text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text((bar_right + 4 - tw, time_y), remain_text, font=font,
                  fill=(140, 140, 150, 255))

        path = os.path.join(frame_dir, f"prog_{i:04d}.png")
        img.save(path, "PNG")
        paths.append(path)

    return paths


def _make_glow_cover(cover_path: str, output_dir: str) -> str:
    """给封面图加外发光效果（多层模糊叠加）。"""
    from PIL import Image, ImageFilter
    cover = Image.open(cover_path).convert("RGBA")

    # 创建发光层：放大 + 模糊 + 降低透明度
    glow_size = (SQUARE_SIZE + 80, SQUARE_SIZE + 80)
    glow = cover.resize(glow_size, Image.LANCZOS).filter(
        ImageFilter.GaussianBlur(radius=18)
    )
    # 降低不透明度
    alpha = glow.split()[3]
    alpha = alpha.point(lambda p: int(p * 0.5))
    glow.putalpha(alpha)

    # 合成：发光层在下方，封面在中央
    canvas = Image.new("RGBA", glow_size, (0, 0, 0, 0))
    canvas.paste(glow, (0, 0), glow)
    cover_x = (glow_size[0] - SQUARE_SIZE) // 2
    cover_y = (glow_size[1] - SQUARE_SIZE) // 2
    canvas.paste(cover, (cover_x, cover_y), cover)

    path = os.path.join(output_dir, "cover_glow.png")
    canvas.save(path, "PNG")
    return path


def compose_video(cover_path: str, audio_path: str, srt_path: str,
                  output_dir: str, segments: List[dict]) -> str:
    """合成播客风格竖屏视频。

    Args:
        cover_path: 旧版封面图（兼容保留，实际用 square cover）
        audio_path: 音频 MP3 路径
        srt_path: SRT 字幕路径（兼容保留）
        output_dir: 输出目录
        segments: 带时间戳的字幕段

    Returns:
        输出视频路径
    """
    output_path = os.path.join(output_dir, "output.mp4")
    duration = _get_audio_duration(audio_path)
    ffmpeg = _find_exec("ffmpeg")

    # 模板 ID 从输出目录推导困难，用默认深蓝
    template_id = "deep_blue"
    topic = segments[0]["text"] if segments else "每日博客"
    # 实际 topic 从外部传入更合理，但为保持签名兼容，从 segments 取第一句做 fallback
    # 真正的 topic 由 routes 层通过调用 make_square_cover 之前传入
    # 这里我们直接使用已生成的 cover_square.png（由 routes 层提前生成）

    # 检查是否已有 cover_square.png（routes 层会先生成）
    square_cover_path = os.path.join(output_dir, "cover_square.png")
    if not os.path.exists(square_cover_path):
        # 兼容旧调用：没有 square cover 时直接用 cover_path
        square_cover_path = cover_path

    # 背景图
    bg_path = os.path.join(output_dir, "background.png")
    if not os.path.exists(bg_path):
        make_blurred_background(square_cover_path, template_id, output_dir)

    # 标题图
    title_path = os.path.join(output_dir, "title.png")
    if not os.path.exists(title_path):
        make_title_image(topic, output_dir)

    # 发光封面（每次都重新生成，确保封面变化时同步更新）
    glow_cover_path = _make_glow_cover(square_cover_path, output_dir)

    # 字幕图片（展开后的帧列表，每项含 path/start/end）
    sub_frames = render_subtitles(segments, output_dir)

    # 波形帧序列
    wave_paths = render_waveform_frames(duration, FPS, output_dir)

    # 进度条帧序列
    prog_paths = _render_progress_frames(duration, output_dir)

    # ========== 构建 FFmpeg filter_complex ==========
    # 输入编号：
    #   [0] = background.png (静态)
    #   [1] = audio.mp3
    #   [2] = cover_glow.png (静态)
    #   [3] = title.png (静态)
    #   [4..4+N-1] = sub_XXX.png (字幕帧)
    #   [4+N] = wave_frames (序列)
    #   [5+N] = prog_frames (序列)

    n_subs = len(sub_frames)
    wave_input_idx = 4 + n_subs
    prog_input_idx = wave_input_idx + 1

    filter_parts = []
    prev = "base"

    # 起始：背景图作为 base
    filter_parts.append(f"[0:v]scale={VIDEO_WIDTH}:{VIDEO_HEIGHT}[base]")

    # 叠加发光封面（居中偏上，发光层比封面大 80px，整体向上偏移让封面在 COVER_Y 位置）
    cover_x = (VIDEO_WIDTH - (SQUARE_SIZE + 80)) // 2
    cover_y = COVER_Y - 40  # 发光层比封面大，上移补偿
    filter_parts.append(
        f"[{prev}][2:v]overlay={cover_x}:{cover_y}[with_cover]"
    )
    prev = "with_cover"

    # 叠加标题
    filter_parts.append(
        f"[{prev}][3:v]overlay=0:{TITLE_Y}[with_title]"
    )
    prev = "with_title"

    # 叠加字幕（按时间段显示，展开后的每一帧对应一个时间段）
    for idx, sub_frame in enumerate(sub_frames):
        sub_input = 4 + idx
        start = sub_frame["start"]
        end = sub_frame["end"]
        next_label = f"sub{idx}"
        sub_y = 1230
        filter_parts.append(
            f"[{prev}][{sub_input}:v]overlay=0:{sub_y}:"
            f"enable='between(t,{start},{end})'[{next_label}]"
        )
        prev = next_label

    # 叠加波形动画
    filter_parts.append(
        f"[{prev}][{wave_input_idx}:v]overlay=0:{WAVEFORM_Y}[with_wave]"
    )
    prev = "with_wave"

    # 叠加进度条动画（上移避免抖音底部UI遮挡，底部留约360px安全区）
    prog_y = 1460
    filter_parts.append(
        f"[{prev}][{prog_input_idx}:v]overlay=0:{prog_y}[final]"
    )

    filter_complex = ";".join(filter_parts)

    # ========== 构建 FFmpeg 命令 ==========
    cmd = [ffmpeg, "-y"]
    # 背景（循环静态图）
    cmd.extend(["-loop", "1", "-i", bg_path])
    # 音频
    cmd.extend(["-i", audio_path])
    # 发光封面（静态）
    cmd.extend(["-loop", "1", "-i", glow_cover_path])
    # 标题（静态）
    cmd.extend(["-loop", "1", "-i", title_path])
    # 字幕图片（每张静态）
    for frame in sub_frames:
        cmd.extend(["-loop", "1", "-i", frame["path"]])
    # 波形帧序列
    wave_dir = os.path.join(output_dir, "wave_frames")
    cmd.extend([
        "-framerate", str(FPS),
        "-i", os.path.join(wave_dir, "wave_%04d.png"),
    ])
    # 进度条帧序列
    prog_dir = os.path.join(output_dir, "prog_frames")
    cmd.extend([
        "-framerate", str(FPS),
        "-i", os.path.join(prog_dir, "prog_%04d.png"),
    ])

    cmd.extend([
        "-filter_complex", filter_complex,
        "-map", "[final]",
        "-map", "1:a",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        output_path,
    ])

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"FFmpeg 合成失败:\nstderr: {result.stderr[-3000:]}"
        )
    return output_path
