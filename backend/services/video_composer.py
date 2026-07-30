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
    make_blurred_background,
    make_player_controls,
    make_square_cover,
    make_title_image,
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


def _make_glow_layer(cover_path: str, output_dir: str) -> str:
    """创建精致的多层径向渐变光晕层（中心亮、外围柔，有层次感）。"""
    from PIL import Image, ImageDraw
    glow_size = (SQUARE_SIZE + 200, SQUARE_SIZE + 200)
    center_x = glow_size[0] // 2
    center_y = glow_size[1] // 2
    max_radius = glow_size[0] // 2

    img = Image.new("RGBA", glow_size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 外层大光晕（最柔和）
    num_layers_outer = 40
    for i in range(num_layers_outer):
        ratio = i / num_layers_outer
        radius = int(max_radius * (0.5 + ratio * 0.5))
        alpha = int(18 * (1 - ratio) * (1 - ratio))
        if alpha <= 0:
            continue
        draw.ellipse(
            [center_x - radius, center_y - radius, center_x + radius, center_y + radius],
            fill=(150, 190, 255, alpha),
        )
    
    # 中层光晕（更亮）
    num_layers_mid = 30
    for i in range(num_layers_mid):
        ratio = i / num_layers_mid
        radius = int(max_radius * 0.6 * (0.3 + ratio * 0.7))
        alpha = int(35 * (1 - ratio))
        if alpha <= 0:
            continue
        draw.ellipse(
            [center_x - radius, center_y - radius, center_x + radius, center_y + radius],
            fill=(180, 210, 255, alpha),
        )
    
    # 内层紧贴封面的亮光（最亮）
    num_layers_inner = 20
    for i in range(num_layers_inner):
        ratio = i / num_layers_inner
        radius = int(SQUARE_SIZE // 2 + 10 + ratio * 40)
        alpha = int(60 * (1 - ratio) * (1 - ratio))
        if alpha <= 0:
            continue
        draw.ellipse(
            [center_x - radius, center_y - radius, center_x + radius, center_y + radius],
            fill=(220, 235, 255, alpha),
        )

    path = os.path.join(output_dir, "glow_layer.png")
    img.save(path, "PNG")
    return path


def _make_rotatable_cover(cover_path: str, output_dir: str) -> str:
    """创建纯圆形封面（透明背景，用于旋转）。"""
    from PIL import Image
    cover = Image.open(cover_path).convert("RGBA")

    path = os.path.join(output_dir, "rotatable_cover.png")
    cover.save(path, "PNG")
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

    # 分离发光层和圆形封面（发光层静态，圆形封面旋转）
    glow_layer_path = _make_glow_layer(square_cover_path, output_dir)
    rotatable_cover_path = _make_rotatable_cover(square_cover_path, output_dir)

    # 字幕图片（展开后的帧列表，每项含 path/start/end）
    sub_frames = render_subtitles(segments, output_dir)

    # 波形帧序列
    wave_paths = render_waveform_frames(duration, FPS, output_dir)

    # 底部播放器装饰图标
    player_controls_path = make_player_controls(output_dir)

    # ========== 构建 FFmpeg filter_complex ==========
    # 输入编号：
    #   [0] = background.png (静态)
    #   [1] = audio.mp3
    #   [2] = glow_layer.png (静态发光层)
    #   [3] = rotatable_cover.png (旋转圆形封面)
    #   [4] = title.png (静态)
    #   [5..5+N-1] = sub_XXX.png (字幕帧)
    #   [5+N] = wave_frames (序列)
    #   [5+N+1] = player_controls.png (静态)

    n_subs = len(sub_frames)
    wave_input_idx = 5 + n_subs
    player_input_idx = wave_input_idx + 1

    filter_parts = []
    prev = "base"

    # 起始：背景图作为 base
    filter_parts.append(f"[0:v]scale={VIDEO_WIDTH}:{VIDEO_HEIGHT}[base]")

    # 叠加静态发光层（居中偏上，发光层比封面大 200px）
    glow_x = (VIDEO_WIDTH - (SQUARE_SIZE + 200)) // 2
    glow_y = COVER_Y - 100
    filter_parts.append(
        f"[{prev}][2:v]overlay={glow_x}:{glow_y}[with_glow]"
    )
    prev = "with_glow"

    # 圆形封面缓慢旋转效果（视频期间转一圈），c=none 保持透明背景
    filter_parts.append(
        f"[3:v]format=rgba,rotate=2*PI*t/{duration}:ow=iw:oh=ih:c=none[rotated_cover]"
    )
    # 叠加旋转的圆形封面（居中偏上，与发光层对齐）
    cover_x = (VIDEO_WIDTH - SQUARE_SIZE) // 2
    cover_y = COVER_Y
    filter_parts.append(
        f"[{prev}][rotated_cover]overlay={cover_x}:{cover_y}[with_cover]"
    )
    prev = "with_cover"

    # 叠加标题
    filter_parts.append(
        f"[{prev}][4:v]overlay=0:{TITLE_Y}[with_title]"
    )
    prev = "with_title"

    # 叠加字幕（按时间段显示，直接用 overlay 的 enable 控制，避免 fade 滤镜时间轴问题）
    if sub_frames:
        for idx, sub_frame in enumerate(sub_frames):
            sub_input = 5 + idx
            start = sub_frame["start"]
            end = sub_frame["end"]
            next_label = f"sub{idx}" if idx < len(sub_frames) - 1 else "with_sub"
            sub_y = 1200
            filter_parts.append(
                f"[{prev}][{sub_input}:v]overlay=0:{sub_y}:"
                f"enable='between(t,{start},{end})'[{next_label}]"
            )
            prev = next_label

    # 叠加波形动画（放在字幕下方，预留足够空间避免重叠）
    wave_y = 1430
    if not sub_frames:
        filter_parts.append(
            f"[{prev}][{wave_input_idx}:v]overlay=0:{wave_y}[with_wave]"
        )
    else:
        filter_parts.append(
            f"[{prev}][{wave_input_idx}:v]overlay=0:{wave_y}[with_wave]"
        )
    prev = "with_wave"

    # 叠加底部播放器控制栏（装饰用，大尺寸）
    player_y = 1560
    filter_parts.append(
        f"[{prev}][{player_input_idx}:v]overlay=0:{player_y}[final]"
    )

    filter_complex = ";".join(filter_parts)

    # ========== 构建 FFmpeg 命令 ==========
    cmd = [ffmpeg, "-y"]
    # 背景（循环静态图）
    cmd.extend(["-loop", "1", "-i", bg_path])
    # 音频
    cmd.extend(["-i", audio_path])
    # 发光层（静态，不旋转）
    cmd.extend(["-loop", "1", "-i", glow_layer_path])
    # 圆形封面（旋转）
    cmd.extend(["-loop", "1", "-i", rotatable_cover_path])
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
    
    # 底部播放器控制栏（静态）
    cmd.extend(["-loop", "1", "-i", player_controls_path])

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
