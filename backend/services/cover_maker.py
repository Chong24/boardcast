"""图像生成模块：正方形圆角封面、模糊背景、标题区、波形、字幕。

整体视觉风格参考播客播放界面：
- 背景：封面图模糊放大 + 暗色遮罩
- 中部：正方形圆角封面（带外发光）
- 下方：主标题（大白字）+ 频道名（小灰字）
- 底部：动态波形 + 进度条 + 时间文字
"""
import math
import os
import random
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config import TEMPLATES_DIR, FONTS_DIR, VIDEO_WIDTH, VIDEO_HEIGHT

# ========== 模板定义 ==========
TEMPLATES = [
    {
        "id": "deep_blue",
        "name": "深蓝专业",
        "start_color": (18, 28, 55),
        "end_color": (8, 12, 30),
        "title_color": (255, 255, 255),
        "accent_color": (80, 140, 255),
    },
    {
        "id": "warm_orange",
        "name": "暖橙活力",
        "start_color": (200, 70, 20),
        "end_color": (60, 20, 10),
        "title_color": (255, 255, 255),
        "accent_color": (255, 160, 60),
    },
    {
        "id": "forest_green",
        "name": "森林自然",
        "start_color": (30, 90, 60),
        "end_color": (10, 30, 20),
        "title_color": (255, 255, 255),
        "accent_color": (80, 200, 140),
    },
]

# macOS 系统中文字体候选
FONT_CANDIDATES = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
]

# 布局常量
SQUARE_SIZE = 640          # 正方形封面边长（稍微缩小，给周围更多呼吸空间）
COVER_RADIUS = 20          # 封面圆角
COVER_Y = 260              # 封面顶部 Y 坐标
TITLE_Y = 980              # 标题顶部 Y 坐标
WAVEFORM_Y = 1160          # 波形顶部 Y 坐标（避开抖音底部UI）
WAVEFORM_HEIGHT = 70       # 波形高度
CHANNEL_NAME = "每日博客"  # 默认频道名


def _resolve_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """加载中文字体。"""
    candidates = FONT_CANDIDATES if not bold else [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_width: int,
               draw: ImageDraw.ImageDraw) -> List[str]:
    """按像素宽度自动换行。"""
    lines = []
    current = ""
    for char in text:
        candidate = current + char
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] > max_width and current:
            lines.append(current)
            current = char
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _draw_gradient(img: Image.Image, start_color: tuple, end_color: tuple) -> None:
    """在图片上绘制垂直渐变（从 start 到 end）。"""
    width, height = img.size
    draw = ImageDraw.Draw(img)
    for y in range(height):
        ratio = y / max(height - 1, 1)
        r = int(start_color[0] + (end_color[0] - start_color[0]) * ratio)
        g = int(start_color[1] + (end_color[1] - start_color[1]) * ratio)
        b = int(start_color[2] + (end_color[2] - start_color[2]) * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))


def list_templates() -> List[dict]:
    """返回可用模板列表。"""
    return [{"id": t["id"], "name": t["name"]} for t in TEMPLATES]


# ========== 1. 正方形圆角封面 ==========

def make_square_cover(topic: str, template_id: str, output_dir: str) -> str:
    """使用默认圆形封面图（带麦克风图标的每日博客logo）。

    Args:
        topic: 博客主题
        template_id: 模板 ID
        output_dir: 输出目录

    Returns:
        cover_square.png 路径
    """
    cover_path = os.path.join(output_dir, "cover_square.png")
    backend_root = os.path.dirname(os.path.dirname(__file__))
    static_dir = os.path.join(backend_root, "static")
    default_cover = os.path.join(static_dir, "default_cover.png")
    if not os.path.exists(default_cover):
        default_cover = os.path.join(static_dir, "default_cover.jpg")
    if os.path.exists(default_cover):
        img = Image.open(default_cover).convert("RGB")
        img = img.resize((SQUARE_SIZE, SQUARE_SIZE), Image.LANCZOS)
        circle_mask = _make_circle_mask(SQUARE_SIZE)
        img = img.convert("RGBA")
        img.putalpha(circle_mask)
        img.save(cover_path, "PNG")
    else:
        template = next((t for t in TEMPLATES if t["id"] == template_id), TEMPLATES[0])
        size = SQUARE_SIZE
        img = Image.new("RGB", (size, size))
        _draw_gradient(img, template["start_color"], template["end_color"])
        draw = ImageDraw.Draw(img)

        title_font = _resolve_font(72, bold=True)
        max_title_width = size - 120
        title_lines = _wrap_text(topic, title_font, max_title_width, draw)
        line_height = 96
        total_height = len(title_lines) * line_height
        start_y = (size - total_height) // 2

        for i, line in enumerate(title_lines):
            bbox = draw.textbbox((0, 0), line, font=title_font)
            line_width = bbox[2] - bbox[0]
            x = (size - line_width) // 2
            y = start_y + i * line_height
            draw.text((x + 2, y + 2), line, font=title_font, fill=(0, 0, 0, 160))
            draw.text((x, y), line, font=title_font, fill=template["title_color"])

        img = img.convert("RGBA")
        circle_mask = _make_circle_mask(SQUARE_SIZE)
        img.putalpha(circle_mask)
        img.save(cover_path, "PNG")
    return cover_path


def _round_corners(img: Image.Image, radius: int) -> Image.Image:
    """给图片加圆角（返回 RGBA）。"""
    img = img.convert("RGBA")
    mask = Image.new("L", img.size, 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([(0, 0), img.size], radius=radius, fill=255)
    img.putalpha(mask)
    return img


def _make_circle_mask(size: int) -> Image.Image:
    """创建圆形遮罩（用于圆形封面）。"""
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse([(2, 2), (size - 3, size - 3)], fill=255)
    return mask


def prepare_custom_cover(image_path: str, output_dir: str) -> str:
    """将用户上传的任意图片处理为标准圆形封面。

    - 居中裁剪为正方形
    - 缩放到 SQUARE_SIZE
    - 加圆形遮罩
    - 保存为 cover_square.png

    Args:
        image_path: 用户上传图片路径
        output_dir: 输出目录

    Returns:
        cover_square.png 路径
    """
    img = Image.open(image_path).convert("RGB")
    w, h = img.size

    # 居中裁剪为正方形
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    img = img.crop((left, top, left + side, top + side))

    # 缩放到标准尺寸
    img = img.resize((SQUARE_SIZE, SQUARE_SIZE), Image.LANCZOS)

    # 加圆形遮罩
    img = img.convert("RGBA")
    circle_mask = _make_circle_mask(SQUARE_SIZE)
    img.putalpha(circle_mask)

    out_path = os.path.join(output_dir, "cover_square.png")
    img.save(out_path, "PNG")
    return out_path


# ========== 2. 模糊化全屏背景 ==========

def make_blurred_background(cover_path: str, template_id: str, output_dir: str) -> str:
    """生成模板渐变背景（带光斑装饰，增强视觉层次感）。

    Args:
        cover_path: 正方形封面路径
        template_id: 模板 ID（取渐变色作为背景）

    Returns:
        background.png 路径
    """
    template = next((t for t in TEMPLATES if t["id"] == template_id), TEMPLATES[0])
    bg = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), (10, 10, 12))
    _draw_gradient(bg, template["start_color"], template["end_color"])

    accent = template["accent_color"]
    
    # 用 RGBA 模式绘制光斑，最后合成
    glow_layer = Image.new("RGBA", (VIDEO_WIDTH, VIDEO_HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(glow_layer)
    
    # 左上角大光斑
    glow_x1, glow_y1 = -100, -150
    glow_r1 = 400
    for i in range(25):
        ratio = i / 25
        r = int(glow_r1 * ratio)
        alpha = int(70 * (1 - ratio) * (1 - ratio))
        if alpha <= 0:
            continue
        draw.ellipse(
            [glow_x1 - r, glow_y1 - r, glow_x1 + r, glow_y1 + r],
            fill=(accent[0], accent[1], accent[2], alpha),
        )
    
    # 右下角大光斑
    glow_x2, glow_y2 = VIDEO_WIDTH + 100, VIDEO_HEIGHT + 100
    glow_r2 = 500
    for i in range(25):
        ratio = i / 25
        r = int(glow_r2 * ratio)
        alpha = int(55 * (1 - ratio) * (1 - ratio))
        if alpha <= 0:
            continue
        draw.ellipse(
            [glow_x2 - r, glow_y2 - r, glow_x2 + r, glow_y2 + r],
            fill=(accent[0], accent[1], accent[2], alpha),
        )
    
    # 中间偏右小白光斑（点缀）
    glow_x3, glow_y3 = VIDEO_WIDTH - 100, 550
    glow_r3 = 150
    for i in range(15):
        ratio = i / 15
        r = int(glow_r3 * ratio)
        alpha = int(30 * (1 - ratio))
        if alpha <= 0:
            continue
        draw.ellipse(
            [glow_x3 - r, glow_y3 - r, glow_x3 + r, glow_y3 + r],
            fill=(255, 255, 255, alpha),
        )
    
    # 合成光斑到背景
    bg = Image.alpha_composite(bg.convert("RGBA"), glow_layer).convert("RGB")
    draw = ImageDraw.Draw(bg)

    # 水印
    watermark_font = _resolve_font(24)
    watermark_text = "@普通人的播客"
    margin = 40
    draw.text((margin, margin), watermark_text, font=watermark_font, fill=(200, 210, 230))

    bg_path = os.path.join(output_dir, "background.png")
    bg.save(bg_path, "PNG")
    return bg_path


# ========== 3. 标题区 ==========

def make_title_image(topic: str, output_dir: str) -> str:
    """生成标题区图片（主标题 + 频道名 + 装饰线），透明背景，更具设计感。

    Returns:
        title.png 路径（宽度 = VIDEO_WIDTH，高度 = 240）
    """
    width = VIDEO_WIDTH
    height = 240
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 主标题
    title_font = _resolve_font(58, bold=True)
    max_width = width - 200
    lines = _wrap_text(topic, title_font, max_width, draw)
    line_height = 76
    total_h = len(lines) * line_height
    start_y = 20

    # 标题装饰：左右两侧短横线
    accent_color = (120, 170, 255, 200)
    line_y = start_y + total_h // 2 - 1
    
    # 先画文字阴影（更柔和的多层阴影）
    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=title_font)
        line_w = bbox[2] - bbox[0]
        x = (width - line_w) // 2
        y = start_y + i * line_height
        
        # 多层柔和阴影
        for offset in [4, 2]:
            draw.text((x + offset, y + offset), line, font=title_font, fill=(0, 0, 0, 100))
        
        # 主文字（纯白色，更亮）
        draw.text((x, y), line, font=title_font, fill=(255, 255, 255, 255))
    
    # 计算标题总宽度用于装饰线
    max_line_w = 0
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=title_font)
        line_w = bbox[2] - bbox[0]
        if line_w > max_line_w:
            max_line_w = line_w
    
    # 装饰横线（标题下方）
    decor_y = start_y + total_h + 10
    decor_line_w = 60
    decor_gap = 20
    center_x = width // 2
    
    # 左侧装饰线
    draw.rounded_rectangle(
        [center_x - decor_gap - decor_line_w, decor_y, center_x - decor_gap, decor_y + 3],
        radius=2,
        fill=accent_color,
    )
    # 右侧装饰线
    draw.rounded_rectangle(
        [center_x + decor_gap, decor_y, center_x + decor_gap + decor_line_w, decor_y + 3],
        radius=2,
        fill=accent_color,
    )
    # 中间小圆点
    draw.ellipse(
        [center_x - 4, decor_y - 2, center_x + 4, decor_y + 5],
        fill=accent_color,
    )

    # 频道名（更精致的排版）
    sub_font = _resolve_font(26)
    sub_text = CHANNEL_NAME + " · 每日更新"
    bbox = draw.textbbox((0, 0), sub_text, font=sub_font)
    sub_w = bbox[2] - bbox[0]
    sub_x = (width - sub_w) // 2
    sub_y = decor_y + 20
    draw.text((sub_x, sub_y), sub_text, font=sub_font,
              fill=(180, 190, 210, 220))

    title_path = os.path.join(output_dir, "title.png")
    img.save(title_path, "PNG")
    return title_path


# ========== 4. 动态波形 ==========

def render_waveform_frames(duration: float, fps: int, output_dir: str) -> List[str]:
    """生成动态波形帧序列（渐变柱状波形，中间亮两侧暗，带中心点发光）。

    思路：生成一组随机柱高，每帧做相位偏移模拟跳动，
    中间柱子高、两侧逐渐降低，形成自然的视觉焦点。
    颜色从中心白色向两侧渐变为淡蓝色。

    Args:
        duration: 总时长（秒）
        fps: 帧率
        output_dir: 输出目录

    Returns:
        帧图片路径列表，每帧宽度 VIDEO_WIDTH，高度 WAVEFORM_HEIGHT + 20
    """
    total_frames = int(duration * fps)
    num_bars = 52
    bar_width = 8
    gap = 7
    total_wave_width = num_bars * bar_width + (num_bars - 1) * gap
    start_x = (VIDEO_WIDTH - total_wave_width) // 2

    # 生成基础柱高数组
    random.seed(42)
    base_heights = [random.uniform(0.3, 0.85) for _ in range(num_bars)]

    frame_paths = []
    frame_dir = os.path.join(output_dir, "wave_frames")
    os.makedirs(frame_dir, exist_ok=True)

    frame_h = WAVEFORM_HEIGHT + 30
    mid_y = frame_h // 2

    for i in range(total_frames):
        t = i / fps
        envelope = 1.0
        if t < 0.5:
            envelope = t / 0.5
        elif t > duration - 0.5:
            envelope = max(0.0, (duration - t) / 0.5)

        phase = t * 3.5
        img = Image.new("RGBA", (VIDEO_WIDTH, frame_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        for bi in range(num_bars):
            # 从中间向两侧的距离比例（0 = 中间，1 = 最外侧）
            dist_from_center = abs(bi - num_bars // 2) / (num_bars // 2)
            
            # 柱高：中间高、两侧低，形成自然的波形形态
            height_mod = 1.0 - dist_from_center * 0.6
            
            wave = math.sin(phase + bi * 0.5) * 0.35 + 0.5
            h_ratio = base_heights[bi] * 0.35 + wave * 0.65
            h_ratio = max(0.08, min(1.0, h_ratio * envelope * height_mod))
            bar_h = int(WAVEFORM_HEIGHT * h_ratio)

            x = start_x + bi * (bar_width + gap)
            y_top = mid_y - bar_h // 2
            y_bot = mid_y + bar_h // 2

            # 颜色渐变：中间白色，向两侧渐变到淡蓝色
            # 透明度：中间高，两侧低
            alpha = int(255 * (1.0 - dist_from_center * 0.5))
            
            # 颜色：中心纯白，逐渐过渡到淡蓝白色
            if dist_from_center < 0.3:
                r, g, b = 255, 255, 255
            elif dist_from_center < 0.7:
                t_color = (dist_from_center - 0.3) / 0.4
                r = 255
                g = 255
                b = int(255 * (1 - t_color) + 200 * t_color)
            else:
                r, g, b = 220, 230, 255
            
            # 每根柱子圆角矩形
            draw.rounded_rectangle(
                [(x, y_top), (x + bar_width, y_bot)],
                radius=bar_width // 2,
                fill=(r, g, b, alpha),
            )
        
        # 中心发光点（指示播放状态）
        center_idx = num_bars // 2
        center_x = start_x + center_idx * (bar_width + gap) + bar_width // 2
        
        # 中心点光晕
        for offset in [8, 6, 4, 2]:
            alpha = int(80 / offset)
            draw.ellipse(
                [center_x - offset, mid_y - offset, center_x + offset, mid_y + offset],
                fill=(120, 170, 255, alpha),
            )
        # 中心亮点
        draw.ellipse(
            [center_x - 3, mid_y - 3, center_x + 3, mid_y + 3],
            fill=(255, 255, 255, 255),
        )

        frame_path = os.path.join(frame_dir, f"wave_{i:04d}.png")
        img.save(frame_path, "PNG")
        frame_paths.append(frame_path)

    return frame_paths


# ========== 5. 底部播放器装饰图标 ==========

def make_player_controls(output_dir: str) -> str:
    """生成底部播放器控制栏装饰图标（纯装饰，无实际功能）。

    包含：左侧列表图标、上一曲、播放/暂停、下一曲、右侧倍速按钮。
    风格：白色半透明，简洁现代，大尺寸更醒目。

    Returns:
        player_controls.png 路径
    """
    width = VIDEO_WIDTH
    height = 120
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    icon_color = (255, 255, 255, 210)
    accent_color = (120, 170, 255, 230)
    center_y = height // 2

    # ========== 左侧：列表/展厅图标 ==========
    list_x = 80
    list_size = 40
    
    # 三条横线（列表图标）
    line_w = 34
    line_h = 4
    line_gap = 10
    for i in range(3):
        y = center_y - line_gap + i * line_gap - line_h // 2
        draw.rounded_rectangle(
            [list_x - line_w // 2, y, list_x + line_w // 2, y + line_h],
            radius=line_h // 2,
            fill=icon_color,
        )

    # ========== 中间：控制按钮 ==========
    center_x = width // 2
    btn_spacing = 110

    # 上一曲（双左箭头）
    prev_x = center_x - btn_spacing
    prev_size = 40
    _draw_skip_icon(draw, prev_x, center_y, prev_size, direction="left", color=icon_color)

    # 播放/暂停按钮（大圆形背景 + 三角形）
    play_r = 42
    play_x = center_x
    play_y = center_y
    
    # 圆形背景（带发光效果）
    for offset in [8, 6, 4, 2]:
        alpha = int(60 / (offset / 2))
        draw.ellipse(
            [play_x - play_r - offset, play_y - play_r - offset,
             play_x + play_r + offset, play_y + play_r + offset],
            fill=(120, 170, 255, alpha),
        )
    draw.ellipse(
        [play_x - play_r, play_y - play_r, play_x + play_r, play_y + play_r],
        fill=accent_color,
    )
    
    # 播放三角形
    tri_size = 26
    tri_points = [
        (play_x - tri_size // 3, play_y - tri_size // 2),
        (play_x - tri_size // 3, play_y + tri_size // 2),
        (play_x + tri_size // 2, play_y),
    ]
    draw.polygon(tri_points, fill=(255, 255, 255, 255))

    # 下一曲（双右箭头）
    next_x = center_x + btn_spacing
    next_size = 40
    _draw_skip_icon(draw, next_x, center_y, next_size, direction="right", color=icon_color)

    # ========== 右侧：倍速按钮 ==========
    speed_x = width - 80
    speed_text = "1.0x"
    speed_font = _resolve_font(28, bold=True)
    speed_bbox = draw.textbbox((0, 0), speed_text, font=speed_font)
    speed_w = speed_bbox[2] - speed_bbox[0]
    speed_h = speed_bbox[3] - speed_bbox[1]
    
    # 按钮背景（圆角矩形）
    btn_pad_x = 20
    btn_pad_y = 12
    btn_w = speed_w + btn_pad_x * 2
    btn_h = speed_h + btn_pad_y * 2
    btn_x = speed_x - btn_w // 2
    btn_y = center_y - btn_h // 2
    
    draw.rounded_rectangle(
        [btn_x, btn_y, btn_x + btn_w, btn_y + btn_h],
        radius=btn_h // 2,
        fill=(255, 255, 255, 35),
        outline=icon_color,
        width=2,
    )
    
    # 倍速文字
    text_x = speed_x - speed_w // 2 - speed_bbox[0]
    text_y = center_y - speed_h // 2 - speed_bbox[1]
    draw.text((text_x, text_y), speed_text, font=speed_font, fill=icon_color)

    out_path = os.path.join(output_dir, "player_controls.png")
    img.save(out_path, "PNG")
    return out_path


def _draw_skip_icon(draw, cx: int, cy: int, size: int, direction: str, color: tuple):
    """绘制上一曲/下一曲图标（双箭头）。"""
    arrow_w = size // 2
    arrow_h = size
    gap = arrow_w // 4  # 两个箭头之间的间距
    
    if direction == "left":
        # 双左箭头：两个三角形尖都朝左
        # 第一个三角形（右边的）
        tri1 = [
            (cx + arrow_w // 2, cy - arrow_h // 2),
            (cx + arrow_w // 2, cy + arrow_h // 2),
            (cx - arrow_w // 2 + gap, cy),
        ]
        draw.polygon(tri1, fill=color)
        # 第二个三角形（左边的）
        tri2 = [
            (cx - arrow_w // 2 + gap, cy - arrow_h // 2),
            (cx - arrow_w // 2 + gap, cy + arrow_h // 2),
            (cx - arrow_w - arrow_w // 2 + gap, cy),
        ]
        draw.polygon(tri2, fill=color)
    else:
        # 双右箭头：两个三角形尖都朝右
        tri1 = [
            (cx - arrow_w, cy - arrow_h // 2),
            (cx - arrow_w, cy + arrow_h // 2),
            (cx - arrow_w // 4, cy),
        ]
        draw.polygon(tri1, fill=color)
        tri2 = [
            (cx - arrow_w // 4, cy - arrow_h // 2),
            (cx - arrow_w // 4, cy + arrow_h // 2),
            (cx + arrow_w // 2, cy),
        ]
        draw.polygon(tri2, fill=color)


# ========== 6. 进度条 + 时间文字 ==========

def render_progress_frame(duration: float, output_dir: str) -> str:
    """生成单帧静态进度条底图（灰色背景条），进度填充由 FFmpeg 动态绘制。

    Returns:
        progress_base.png 路径
    """
    width = VIDEO_WIDTH
    height = 100
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 进度条背景（细灰色线）
    bar_y = 30
    bar_h = 2
    left = 80
    right = width - 80
    draw.rounded_rectangle(
        [(left, bar_y), (right, bar_y + bar_h)],
        radius=1,
        fill=(80, 80, 90, 255),
    )

    base_path = os.path.join(output_dir, "progress_base.png")
    img.save(base_path, "PNG")
    return base_path


def format_time(seconds: float) -> str:
    """将秒数格式化为 MM:SS。"""
    s = int(seconds)
    m = s // 60
    s = s % 60
    return f"{m:02d}:{s:02d}"


# ========== 6. 字幕（滚动效果） ==========

def _render_two_line_subtitle(lines: List[str], speaker: str, output_path: str,
                               width: int = VIDEO_WIDTH, height: int = 220) -> str:
    """渲染只有两行文字的字幕帧（用于滚动效果）。

    样式：白色文字 + 精致说话人标签 + 多层柔和阴影，无背景底框。
    始终固定显示 2 行。
    """
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    font = _resolve_font(48, bold=True)
    max_text_width = width - 200
    speaker_tag_h = 36
    tag_padding_x = 16
    line_height = 66

    # 说话人标签（更精致的胶囊样式）
    if speaker == "A":
        tag_color = (79, 140, 255, 240)
        tag_glow = (79, 140, 255, 60)
        tag_text = "A"
    else:
        tag_color = (255, 99, 132, 240)
        tag_glow = (255, 99, 132, 60)
        tag_text = "B"

    tag_font = _resolve_font(24, bold=True)
    tag_text_bbox = draw.textbbox((0, 0), tag_text, font=tag_font)
    tag_w = tag_text_bbox[2] - tag_text_bbox[0] + tag_padding_x * 2
    tag_h = speaker_tag_h

    # 计算文字总宽度和居中位置
    max_line_w = 0
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        w = bbox[2] - bbox[0]
        if w > max_line_w:
            max_line_w = w
    total_w = tag_w + 24 + max_line_w
    content_x = (width - total_w) // 2
    tag_x = content_x
    text_start_x = content_x + tag_w + 24

    # 绘制说话人标签（带发光效果）
    tag_y = 20
    
    # 标签外发光
    for offset in [6, 4, 2]:
        alpha = int(40 / (offset / 2))
        draw.rounded_rectangle(
            [tag_x - offset, tag_y - offset, tag_x + tag_w + offset, tag_y + tag_h + offset],
            radius=(tag_h + offset * 2) // 2,
            fill=(tag_color[0], tag_color[1], tag_color[2], alpha),
        )
    
    # 标签主体
    draw.rounded_rectangle(
        [tag_x, tag_y, tag_x + tag_w, tag_y + tag_h],
        radius=tag_h // 2,
        fill=tag_color,
    )
    
    tag_text_x = tag_x + tag_padding_x
    tag_text_y = tag_y + (tag_h - (tag_text_bbox[3] - tag_text_bbox[1])) // 2 - tag_text_bbox[1]
    draw.text((tag_text_x, tag_text_y), tag_text, font=tag_font, fill=(255, 255, 255, 255))

    # 文字区域起始 Y
    text_start_y = tag_y + tag_h + 14

    # 画两行文字（更精致的多层阴影 + 文字发光）
    for i, line in enumerate(lines[:2]):
        if not line:
            continue
        bbox = draw.textbbox((0, 0), line, font=font)
        y = text_start_y + i * line_height - bbox[1]

        # 多层柔和阴影（更自然的投影效果）
        for offset, alpha in [(5, 60), (3, 100), (2, 140)]:
            draw.text((text_start_x + offset, y + offset), line,
                      font=font, fill=(0, 0, 0, alpha))
        
        # 文字外发光（微弱的白色光晕）
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            draw.text((text_start_x + dx, y + dy), line,
                      font=font, fill=(255, 255, 255, 40))
        
        # 主文字（纯白色，更亮更清晰）
        draw.text((text_start_x, y), line, font=font, fill=(255, 255, 255, 255))

    img.save(output_path, "PNG")
    return output_path


def render_subtitles(segments: List[dict], output_dir: str) -> List[dict]:
    """批量渲染字幕，支持滚动效果 + 说话人切换空白间隔。

    规则：
    - 每句字幕比语音早 0.1s 出现、晚 0.15s 消失（给观众反应时间）
    - 说话人切换时，中间留 0.3s 空白间隔，清晰区分不同说话人
    - 超过 2 行的台词自动拆成多帧滚动显示
    - 每帧字幕最少显示 0.8 秒，避免一闪而过

    Returns:
        展开后的字幕帧列表，每项包含：
        {"path": "...", "start": float, "end": float}
    """
    font = _resolve_font(48, bold=True)
    from PIL import ImageDraw
    draw = ImageDraw.Draw(__import__("PIL").Image.new("RGBA", (10, 10)))
    max_text_width = VIDEO_WIDTH - 200

    # 字幕时序参数（秒）
    APPEAR_EARLY = 0.10      # 字幕比语音早出现
    DISAPPEAR_LATE = 0.15   # 字幕比语音晚消失
    SPEAKER_GAP = 0.30      # 说话人切换时的空白间隔
    MIN_DISPLAY = 0.8       # 每帧字幕最少显示时间

    frames = []
    frame_idx = 0

    for seg_idx, seg in enumerate(segments):
        text = seg["text"]
        speaker = seg.get("speaker", "A")
        raw_start = seg["start"]
        raw_end = seg["end"]

        # 基础字幕时间
        sub_start = max(0.0, raw_start - APPEAR_EARLY)
        sub_end = raw_end + DISAPPEAR_LATE

        # 说话人切换时，插入空白间隔
        if seg_idx > 0:
            prev_speaker = segments[seg_idx - 1].get("speaker", "A")
            if prev_speaker != speaker:
                # 缩短上一段字幕的结束时间（让它提前消失）
                if frames:
                    prev = frames[-1]
                    prev_raw_end = segments[seg_idx - 1]["end"]
                    prev["end"] = prev_raw_end
                    sub_start = max(sub_start, prev["end"] + SPEAKER_GAP)

        lines = _wrap_text(text, font, max_text_width, draw)
        sub_duration = sub_end - sub_start

        if len(lines) <= 2:
            display_lines = lines + [""] * (2 - len(lines))
            path = os.path.join(output_dir, f"sub_{frame_idx:04d}.png")
            _render_two_line_subtitle(display_lines, speaker, path)
            # 确保最少显示时间
            actual_end = max(sub_end, sub_start + MIN_DISPLAY)
            frames.append({"path": path, "start": sub_start, "end": actual_end})
            frame_idx += 1
        else:
            # 长句滚动
            num_frames = len(lines) - 1
            hold_time = 0.4
            min_frame_time = MIN_DISPLAY
            remaining = max(0.0, sub_duration - hold_time * 2)
            total_min = num_frames * min_frame_time
            
            if sub_duration < total_min:
                # 时间太短，均匀分配，确保每帧都能看清
                per_frame = sub_duration / num_frames
                frame_times = [sub_start + i * per_frame for i in range(num_frames + 1)]
            elif num_frames <= 2:
                per_frame = sub_duration / num_frames
                frame_times = [sub_start + i * per_frame for i in range(num_frames + 1)]
            else:
                middle_frames = num_frames - 2
                middle_per = max(min_frame_time, remaining / middle_frames) if middle_frames > 0 else remaining
                frame_times = [sub_start]
                frame_times.append(sub_start + hold_time)
                for i in range(middle_frames):
                    frame_times.append(frame_times[-1] + middle_per)
                frame_times.append(sub_end)

            for i in range(num_frames):
                display_lines = [lines[i], lines[i + 1]]
                path = os.path.join(output_dir, f"sub_{frame_idx:04d}.png")
                _render_two_line_subtitle(display_lines, speaker, path)
                # 确保每帧最少显示时间
                frame_start = frame_times[i]
                frame_end = max(frame_times[i + 1], frame_start + min_frame_time)
                frames.append({
                    "path": path,
                    "start": frame_start,
                    "end": frame_end,
                })
                frame_idx += 1

    return frames
