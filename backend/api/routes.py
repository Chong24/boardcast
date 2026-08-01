"""API 路由：/generate /regenerate /generate-demo /templates。"""
import json
import os
import uuid
from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from api.schemas import (
    DialogueItem,
    GenerateRequest,
    GenerateResponse,
    KnowledgeCardRequest,
    KnowledgeCardResponse,
    RegenerateRequest,
    RegenerateResponse,
    SelectTopicResponse,
    TemplateItem,
    TemplateListResponse,
)
from config import OUTPUT_DIR
from services.script_generator import generate_script
from services.topic_selector import select_topic
from services.tts_engine import synthesize
from services.cover_maker import (
    list_templates,
    make_blurred_background,
    make_knowledge_card,
    make_square_cover,
    make_title_image,
    prepare_custom_cover,
)
from services.landscape_renderer import render_broadcast_landscape

router = APIRouter(prefix="/api")

# 预设示例文稿，用于 /generate-demo 接口（跳过 LLM 调用）
DEMO_TOPIC = "AI 如何改变内容创作"
DEMO_SCRIPT = [
    {"speaker": "A", "text": "你好，今天我们来聊聊 AI 如何改变内容创作这个话题。"},
    {"speaker": "B", "text": "好的。AI 确实正在重塑整个内容产业的生产流程，从选题到成稿都有它的影子。"},
    {"speaker": "A", "text": "那你觉得对普通创作者来说，最大的变化是什么？"},
    {"speaker": "B", "text": "我认为是从辅助工具变成了核心生产力。以前写一篇文章要花半天，现在可能只需要半小时。"},
    {"speaker": "A", "text": "这种效率提升会不会导致内容同质化严重？"},
    {"speaker": "B", "text": "这是个好问题。关键在于创作者如何使用 AI，把它当工具而非拐杖，保持自己的独特视角。"},
    {"speaker": "A", "text": "所以未来内容创作者的核心竞争力是什么？"},
    {"speaker": "B", "text": "是洞察力和审美。AI 能生成内容，但决定什么值得说、怎么说才动人，依然是人的能力。"},
]


def _ensure_task_dir(task_id: str) -> str:
    task_dir = os.path.join(OUTPUT_DIR, task_id)
    os.makedirs(task_dir, exist_ok=True)
    return task_dir


def _public_url(task_id: str, filename: str) -> str:
    import time
    return f"/api/output/{task_id}/{filename}?t={int(time.time())}"


def _run_pipeline(
    task_id: str,
    topic: str,
    script_data: List[dict],
    template_id: str = "deep_blue",
    custom_cover_file: Optional[UploadFile] = None,
    episode_number: int | None = None,
) -> GenerateResponse:
    """统一的生成流水线：封面 → TTS → 视频。

    Args:
        task_id: 任务 ID
        topic: 主题
        script_data: 对话文稿列表
        template_id: 模板 ID（无自定义封面时使用，已废弃保留兼容）
        custom_cover_file: 自定义封面图（可选，有则优先使用）
        episode_number: 期数（如 12 → vol.12），缺省时自动递增

    Returns:
        GenerateResponse
    """
    task_dir = _ensure_task_dir(task_id)
    script = [DialogueItem(speaker=d["speaker"], text=d["text"]) for d in script_data]

    # 1. 封面生成：用 Remotion PodcastCover 模板渲染高审美封面（1080×1080）
    #    只换期数+主题，其余固定。替代旧的 PIL make_square_cover。
    try:
        from services.landscape_renderer import render_podcast_cover
        square_cover_path = render_podcast_cover(
            topic=topic,
            episode_number=episode_number,
            title_highlight=[],  # 可后续从标题自动提取
            output_dir=task_dir,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"封面生成失败: {e}")

    # 2. TTS 合成音频 + 字幕
    try:
        _, _, segments = synthesize(script_data, task_dir)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS 合成失败: {e}")

    # 3. 渲染横屏播客视频（BroadcastLandscape 自包含：固定开头 + 固定首页正文 + 音轨）
    final_output_path = os.path.join(task_dir, "output.mp4")
    try:
        render_broadcast_landscape(
            topic=topic,
            segments=segments,
            audio_path=os.path.join(task_dir, "audio.mp3"),
            task_dir=task_dir,
            task_id=task_id,
            episode_number=episode_number,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"视频合成失败: {e}")

    # 保存任务元信息（供后续换封面、恢复文稿等操作使用）
    import json as _json
    info = {"topic": topic, "template_id": template_id, "episode_number": episode_number}
    with open(os.path.join(task_dir, "info.json"), "w") as f:
        _json.dump(info, f, ensure_ascii=False)
    with open(os.path.join(task_dir, "segments.json"), "w") as f:
        _json.dump(segments, f, ensure_ascii=False)
    with open(os.path.join(task_dir, "script.json"), "w") as f:
        _json.dump(script_data, f, ensure_ascii=False)

    return GenerateResponse(
        task_id=task_id,
        topic=topic,
        script=script,
        cover_url=_public_url(task_id, "cover.png"),
        video_url=_public_url(task_id, "output.mp4"),
        segments=segments,
    )


@router.get("/templates", response_model=TemplateListResponse)
def get_templates() -> TemplateListResponse:
    """返回可用封面模板列表。"""
    items = [TemplateItem(id=t["id"], name=t["name"]) for t in list_templates()]
    return TemplateListResponse(templates=items)


@router.get("/regenerate/{task_id}/script")
def get_script(task_id: str) -> dict:
    """获取指定任务的原始文稿（用于恢复编辑后的文稿）。"""
    task_dir = os.path.join(OUTPUT_DIR, task_id)
    if not os.path.isdir(task_dir):
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 不存在")
    
    import json as _json
    script_path = os.path.join(task_dir, "script.json")
    if os.path.exists(script_path):
        with open(script_path, "r", encoding="utf-8") as f:
            return _json.load(f)
    
    segments_path = os.path.join(task_dir, "segments.json")
    if os.path.exists(segments_path):
        with open(segments_path, "r", encoding="utf-8") as f:
            segments = _json.load(f)
            return [{"speaker": s["speaker"], "text": s["text"]} for s in segments]
    
    raise HTTPException(status_code=404, detail=f"任务 {task_id} 没有保存的文稿")


@router.post("/select-topic", response_model=SelectTopicResponse)
def select_topic_endpoint() -> SelectTopicResponse:
    """AI 自动选择热门博客主题。

    根据当前时间背景和社会热点，让 AI 挑选一个有讨论价值的播客主题。
    返回主题标题、推荐理由和切入角度。
    """
    try:
        result = select_topic()
        return SelectTopicResponse(
            title=result["title"],
            reason=result["reason"],
            angle=result["angle"],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"主题选择失败: {e}")


@router.post("/generate", response_model=GenerateResponse)
def generate(req: GenerateRequest) -> GenerateResponse:
    """全流程生成：主题 → 文稿 → TTS → 封面 → 视频。
    
    如果传入了 script 参数，则直接使用用户提供的文稿；
    否则调用大模型生成文稿。
    """
    task_id = uuid.uuid4().hex[:12]

    # 使用用户提供的文稿，或调用大模型生成
    if req.script and len(req.script) > 0:
        script_data = [{"speaker": d.speaker, "text": d.text} for d in req.script]
    else:
        try:
            script_data = generate_script(req.topic)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"文稿生成失败: {e}")

    return _run_pipeline(task_id, req.topic, script_data, req.template_id or "deep_blue", episode_number=req.episode_number)


@router.post("/generate-with-cover", response_model=GenerateResponse)
def generate_with_cover(
    topic: str = Form(..., min_length=1, max_length=200),
    template_id: str = Form(default="deep_blue"),
    episode_number: int | None = Form(default=None),
    cover_image: UploadFile = File(...),
) -> GenerateResponse:
    """全流程生成（带自定义封面）：主题 + 上传封面图 → 文稿 → TTS → 视频。"""
    task_id = uuid.uuid4().hex[:12]

    # 生成对话文稿
    try:
        script_data = generate_script(topic)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文稿生成失败: {e}")

    return _run_pipeline(task_id, topic, script_data, template_id, cover_image, episode_number=episode_number)


@router.post("/generate-demo", response_model=GenerateResponse)
def generate_demo(
    episode_number: int | None = None,
) -> GenerateResponse:
    """示例数据生成：用预设文稿走完整流程（跳过 LLM），用于体验效果。"""
    task_id = uuid.uuid4().hex[:12]
    script_data = [{"speaker": d["speaker"], "text": d["text"]} for d in DEMO_SCRIPT]
    return _run_pipeline(task_id, DEMO_TOPIC, script_data, "deep_blue", episode_number=episode_number)


@router.post("/generate-demo-with-cover", response_model=GenerateResponse)
def generate_demo_with_cover(
    cover_image: UploadFile = File(...),
    topic: str = Form(default=DEMO_TOPIC),
) -> GenerateResponse:
    """示例生成（带自定义封面）：用预设文稿 + 上传的封面图生成视频。"""
    task_id = uuid.uuid4().hex[:12]
    script_data = [{"speaker": d["speaker"], "text": d["text"]} for d in DEMO_SCRIPT]
    return _run_pipeline(task_id, topic, script_data, "deep_blue", cover_image)


@router.post("/regenerate", response_model=RegenerateResponse)
def regenerate(req: RegenerateRequest) -> RegenerateResponse:
    """根据修改后的文稿重新合成音频和视频（封面保持不变）。"""
    task_dir = os.path.join(OUTPUT_DIR, req.task_id)
    if not os.path.isdir(task_dir):
        raise HTTPException(status_code=404, detail=f"任务 {req.task_id} 不存在")

    cover_path = os.path.join(task_dir, "cover.png")
    if not os.path.exists(cover_path):
        raise HTTPException(status_code=400, detail=f"任务 {req.task_id} 缺少封面图，无法重新合成")

    script_data = [{"speaker": d.speaker, "text": d.text} for d in req.script]

    # 重新合成音频 + 字幕
    try:
        _, _, segments = synthesize(script_data, task_dir)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS 合成失败: {e}")

    # 删除旧的缓存文件，强制重新生成标题和背景
    for fname in ["title.png", "background.png", "glow_layer.png", "rotatable_cover.png"]:
        fpath = os.path.join(task_dir, fname)
        if os.path.exists(fpath):
            os.remove(fpath)

    # 重新生成标题图（优先用传入的 topic，否则从 info.json 读取）
    try:
        if req.topic and req.topic.strip():
            topic = req.topic.strip()
            # 更新 info.json 中的 topic
            info_path = os.path.join(task_dir, "info.json")
            if os.path.exists(info_path):
                import json as _json
                with open(info_path, "r") as f:
                    info = _json.load(f)
                info["topic"] = topic
                with open(info_path, "w") as f:
                    _json.dump(info, f, ensure_ascii=False)
        else:
            topic = _read_topic(task_dir)
        make_title_image(topic, task_dir)
        make_blurred_background(cover_path, "deep_blue", task_dir)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"标题生成失败: {e}")

    # 重新合成横屏播客视频（封面保持不变，仅重渲染 BroadcastLandscape）
    final_output_path = os.path.join(task_dir, "output.mp4")
    # 期数优先级：请求参数 > info.json 持久值 > None（自动递增）
    _ep = req.episode_number
    if _ep is None:
        try:
            with open(os.path.join(task_dir, "info.json"), "r") as f:
                _ep = json.load(f).get("episode_number")
        except Exception:
            pass
    try:
        render_broadcast_landscape(
            topic=topic,
            segments=segments,
            audio_path=os.path.join(task_dir, "audio.mp3"),
            task_dir=task_dir,
            task_id=req.task_id,
            episode_number=_ep,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"视频合成失败: {e}")

    # 保存修改后的文稿
    import json as _json
    with open(os.path.join(task_dir, "script.json"), "w") as f:
        _json.dump(script_data, f, ensure_ascii=False)

    return RegenerateResponse(
        task_id=req.task_id,
        video_url=_public_url(req.task_id, "output.mp4"),
        segments=segments,
    )


@router.post("/change-cover", response_model=RegenerateResponse)
def change_cover(
    task_id: str = Form(...),
    cover_image: UploadFile = File(...),
) -> RegenerateResponse:
    """更换已有视频的封面：上传新封面图 → 重生成封面+背景 → 重合成视频。

    音频和字幕保持不变。
    """
    task_dir = os.path.join(OUTPUT_DIR, task_id)
    if not os.path.isdir(task_dir):
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 不存在")

    audio_path = os.path.join(task_dir, "audio.mp3")
    srt_path = os.path.join(task_dir, "subtitle.srt")
    segments_path = os.path.join(task_dir, "segments.json")

    if not os.path.exists(audio_path):
        raise HTTPException(status_code=400, detail=f"任务 {task_id} 缺少音频文件")

    # 读取已有的字幕段信息（如果有保存的话）
    import json
    segments: List[dict] = []
    if os.path.exists(segments_path):
        with open(segments_path, "r") as f:
            segments = json.load(f)
    else:
        # 从 SRT 解析 segments（兜底）
        from services.srt_utils import parse_srt
        segments = parse_srt(srt_path)

    # 1. 处理上传的封面图为标准正方形圆角封面
    try:
        raw_path = os.path.join(task_dir, "cover_raw.jpg")
        with open(raw_path, "wb") as f:
            f.write(cover_image.file.read())
        square_cover_path = prepare_custom_cover(raw_path, task_dir)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"封面处理失败: {e}")

    # 2. 重新生成模糊背景 + 标题图（标题从 info.json 或文件名读取）
    try:
        topic = _read_topic(task_dir)
        make_blurred_background(square_cover_path, "deep_blue", task_dir)
        make_title_image(topic, task_dir)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"背景生成失败: {e}")

    # 3. 重新渲染横屏播客视频（封面仅用于左侧缩略图，BroadcastLandscape 开头用动态今日封面）
    final_output_path = os.path.join(task_dir, "output.mp4")
    # 从 info.json 读取原始期数（保持不变）
    _ep_cc = None
    try:
        with open(os.path.join(task_dir, "info.json"), "r") as f:
            _ep_cc = json.load(f).get("episode_number")
    except Exception:
        pass
    try:
        render_broadcast_landscape(
            topic=topic,
            segments=segments,
            audio_path=audio_path,
            task_dir=task_dir,
            task_id=task_id,
            episode_number=_ep_cc,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"视频合成失败: {e}")

    return RegenerateResponse(
        task_id=task_id,
        video_url=_public_url(task_id, "output.mp4"),
        segments=segments,
    )


@router.get("/download-cover/{task_id}")
def download_cover(task_id: str, ratio: str = "16:9"):
    """下载任务的封面图片，支持多种比例。

    Args:
        task_id: 任务 ID
        ratio: 封面比例，支持 16:9（默认）、4:3、3:4
    """
    from fastapi.responses import FileResponse

    # ratio → 文件名映射
    ratio_map = {
        "16:9": "cover.png",
        "4:3":  "cover_4x3.png",
        "3:4":  "cover_3x4.png",
    }
    filename = ratio_map.get(ratio)
    if not filename:
        raise HTTPException(status_code=400, detail=f"不支持的比例: {ratio}，可选: {', '.join(ratio_map.keys())}")

    task_dir = os.path.join(OUTPUT_DIR, task_id)
    cover_path = os.path.join(task_dir, filename)
    if not os.path.exists(cover_path):
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 的{ratio}封面不存在")
    return FileResponse(
        cover_path,
        media_type="image/png",
        filename=f"podcast-cover-{task_id}-{ratio.replace(':', 'x')}.png",
    )


def _read_topic(task_dir: str) -> str:
    """从任务目录读取主题（优先 info.json，兜底用默认）。"""
    import json
    info_path = os.path.join(task_dir, "info.json")
    if os.path.exists(info_path):
        try:
            with open(info_path, "r") as f:
                data = json.load(f)
                return data.get("topic", "每日博客")
        except Exception:
            pass
    return "每日博客"


def _read_template_id(task_dir: str) -> str:
    """从任务目录读取模板ID（优先 info.json，兜底用 deep_blue）。"""
    import json
    info_path = os.path.join(task_dir, "info.json")
    if os.path.exists(info_path):
        try:
            with open(info_path, "r") as f:
                data = json.load(f)
                return data.get("template_id", "deep_blue")
        except Exception:
            pass
    return "deep_blue"


@router.post("/generate-card", response_model=KnowledgeCardResponse)
def generate_card(req: KnowledgeCardRequest) -> KnowledgeCardResponse:
    """生成知识卡片 PNG（公司故事卡样式）。

    接收结构化数据，渲染为与预览样式 1:1 一致的卡片图片。
    """
    task_id = uuid.uuid4().hex[:12]
    task_dir = _ensure_task_dir(task_id)

    try:
        # 转换时间线事件
        events = [
            {"emoji": e.emoji, "label": e.label, "year": e.year, "style": e.style}
            for e in req.timeline_events
        ]

        card_path = make_knowledge_card(
            category=req.category,
            hot_count=req.hot_count,
            company_name=req.company_name,
            country=req.country,
            section_title=req.section_title,
            body_text=req.body_text,
            timeline_events=events,
            output_dir=task_dir,
            filename="knowledge_card.png",
        )

        return KnowledgeCardResponse(
            card_url=_public_url(task_id, "knowledge_card.png"),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"知识卡片生成失败: {e}")


@router.post("/generate-card-demo", response_model=KnowledgeCardResponse)
def generate_card_demo() -> KnowledgeCardResponse:
    """示例：生成 Wirecard 知识卡片（用于快速测试样式效果）。"""
    task_id = uuid.uuid4().hex[:12]
    task_dir = _ensure_task_dir(task_id)

    demo_body = (
        "Wirecard promised to be Europe's answer to PayPal—a full-"
        "stack payment processor and financial services platform that "
        "would power the digital economy. It offered merchants "
        "payment processing, risk management, issuing services, and "
        "banking infrastructure. The psychological hook was "
        "powerful: a German company with supposed Teutonic "
        "engineering rigor and compliance standards, competing "
        "against American tech giants. For investors, it represented "
        "the rare European fintech unicorn that could challenge "
        "Silicon Valley's dominance in payments. The narrative was "
        "intoxicating—a DAX-30 company valued at €24 billion at its "
        "peak, processing billions in transactions, with blue-chip "
        "clients and partnerships with Visa and Mastercard. It was the "
        "pride of German tech, proof that Europe could build world-"
        "class fintech infrastructure."
    )

    timeline_events = [
        {"emoji": "🌱", "label": "上升", "year": "2015", "style": "up"},
        {"emoji": "📉", "label": "转折", "year": "2020", "style": "down"},
    ]

    try:
        card_path = make_knowledge_card(
            category="Financial & Fintech",
            hot_count=1155,
            company_name="Wirecard",
            country="德国",
            section_title="价值主张",
            body_text=demo_body,
            timeline_events=timeline_events,
            output_dir=task_dir,
            filename="knowledge_card.png",
        )

        return KnowledgeCardResponse(
            card_url=_public_url(task_id, "knowledge_card.png"),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"示例卡片生成失败: {e}")
