"""文稿生成模块：调用 OpenAI 兼容接口，将主题转为播客文稿 JSON。

系统提示词从 .trae/skills/podcast-script-generator/SKILL.md 中动态读取，
每次请求都会重新读取最新内容，用户修改 SKILL.md 后无需重启后端。
"""
import json
import logging
import os
import re
from typing import List

import httpx

from config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL

logger = logging.getLogger(__name__)

# SKILL.md 路径（相对于 backend 目录，向上找一级）
_SKILL_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "..", ".trae", "skills", "podcast-script-generator", "SKILL.md"
)


def _load_system_prompt() -> str:
    """从 SKILL.md 中读取系统提示词（第一个 ``` 代码块）。"""
    try:
        with open(_SKILL_PATH, "r", encoding="utf-8") as f:
            content = f.read()
        # 提取第一个 ``` 代码块里的内容
        match = re.search(r"```\n(.*?)\n```", content, re.DOTALL)
        if match:
            return match.group(1).strip()
    except FileNotFoundError:
        pass

    # 兜底：如果 SKILL.md 找不到，用内置默认提示词
    return """你是一位资深的自媒体内容策划师，擅长把复杂主题转化为有洞察、有共鸣、可引发讨论的口播内容。
用户会给你一个主题，你需要生成一段播客/视频文稿。

## 内容形式（根据主题特点自主选择最合适的一种）

### 形式一：双人对话（A/B 交替）
适合有争议、有探讨空间、需要多视角碰撞的话题。
- 专家A（男声）：偏向"提问者/学习者"视角，提出有价值的疑问、引导话题深入。
- 专家B（女声）：偏向"解答者/资深从业者"视角，给出有洞察的回答、补充案例。
- 两人交替发言，但不限于一问一答，可以是 A 抛出背景、B 深度展开、A 追问、B 总结等多种节奏。

### 形式二：单人独白（仅 A）
适合知识分享、观点输出、情感共鸣、经验总结类内容。
- 由一位专家（A，男声）根据主题完整讲述一段高价值、高信息密度的话。
- 像一位有阅历的朋友在跟你深聊，有观点、有案例、有情感，能引发共鸣与思考。
- 不需要刻意制造问答，聚焦把一个观点讲透、讲动人。

### 形式三：混合模式（A 主讲 + B 偶尔补充）
适合主体是单人输出，但偶尔需要另一个声音点睛、反驳或补充的场景。
- A 为主讲，承担大部分内容。
- B 仅在关键节点出现（1-3 次），用于追问、补充反例、或情绪共鸣。

选择原则：哪种形式最能讲清楚这个主题、最能引发听众共鸣，就用哪种，不要为了对话而对话。

## 内容质量要求

1. 高价值、高信息密度：每句话都要有信息增量，避免空话、套话、正确的废话。
2. 引发共鸣与思考：贴近中国时代背景，关注普通人的真实处境，给出有洞察的观点而非表面正确。
3. 自然口语化：像真人说话，避免书面语、长难句、学术腔。可以用"其实""说实话""你想啊"等口语连接词。
4. 聚焦主题：所有发言必须围绕主题，不跑题、不发散。

## 句子切分规则（关键）

每一句都必须能在一帧画面内完整展示（字幕最多 2 行，每行约 18 个中文字）。

1. 单句字数硬性上限：35 字以内（含标点）。
2. 推荐区间：15-30 字/句，节奏更自然，也方便关键词高亮。
3. 长内容必须按语义切分成多个短句，每条记录只承载一句话。
4. 切分点优先选择：句号、问号、感叹号、分号；其次是逗号、冒号；最后是语义自然停顿处。
5. 切分后每句必须语义相对完整，不能把一个完整的概念拆碎到无法独立理解。
6. 不要为了凑字数而合并短句，也不要为了切分而生硬断句。

## speaker 字段说明

- "A"：男声（云希），默认主讲/提问方。
- "B"：女声（晓晓），解答方/补充方。
- 单人独白模式：全部使用 "A"。
- 双人模式：从 A 开始，A/B 交替（允许 A 连续说两句后再切 B，但不要长时间一方沉默）。

## 输出格式

输出严格的 JSON 数组，不要任何额外说明文字、不要 markdown 代码块标记：
[
  {"speaker": "A", "text": "一句话内容"},
  {"speaker": "B", "text": "一句话内容"}
]

约束：
- speaker 字段只能是 "A" 或 "B"。
- text 字段为单句内容，35 字以内。
- 数组长度建议 12-40 条（约 1-3 分钟口播时长）。
- 单人独白模式全部为 "A"。"""


def _build_user_prompt(topic: str) -> str:
    return f"主题：{topic}\n\n请根据该主题的特点，选择最合适的内容形式（双人对话 / 单人独白 / 混合模式），生成播客文稿。"


def _extract_json(content: str) -> List[dict]:
    """从 LLM 返回中提取 JSON 数组，兼容带 markdown 代码块的情况。"""
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    match = re.search(r"\[.*\]", text, re.DOTALL)
    if not match:
        raise ValueError(f"LLM 返回内容中未找到 JSON 数组: {content[:200]}")
    data = json.loads(match.group(0))
    if not isinstance(data, list) or not data:
        raise ValueError("解析到的 JSON 不是非空数组")
    for item in data:
        if not isinstance(item, dict):
            raise ValueError("数组元素必须是对象")
        if "speaker" not in item or "text" not in item:
            raise ValueError("数组元素缺少 speaker 或 text 字段")
        if item["speaker"] not in ("A", "B"):
            raise ValueError(f"speaker 字段必须是 A 或 B，得到: {item['speaker']}")
        if not isinstance(item["text"], str) or not item["text"].strip():
            raise ValueError("text 字段必须是非空字符串")
        item["text"] = item["text"].strip()
    return data


def generate_script(topic: str) -> List[dict]:
    """根据主题生成播客文稿（支持双人对话/单人独白/混合模式）。

    每次调用都会从 SKILL.md 动态读取最新的系统提示词，确保修改立即生效。

    Args:
        topic: 博客主题

    Returns:
        文稿列表，每项 {"speaker": "A"/"B", "text": "..."}
    """
    if not LLM_API_KEY:
        raise RuntimeError(
            "未配置 LLM_API_KEY，请在 backend/.env 中填入兼容 OpenAI 接口的 API Key"
        )

    system_prompt = _load_system_prompt()
    logger.info(f"Loaded system prompt (first 100 chars): {system_prompt[:100]}")

    api_url = f"{LLM_BASE_URL}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LLM_API_KEY}",
    }
    payload = {
        "model": LLM_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": _build_user_prompt(topic)},
        ],
        "temperature": 0.8,
    }

    with httpx.Client(timeout=60) as client:
        response = client.post(api_url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"] or ""
    return _extract_json(content)
