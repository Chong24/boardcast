"""文稿生成模块：调用 OpenAI 兼容接口，将主题转为两人对话体 JSON。

系统提示词从 .trae/skills/podcast-script-generator/SKILL.md 中读取，
保持与 Skill 定义的单一真源，用户修改 SKILL.md 后重启后端即可生效。
"""
import json
import os
import re
from typing import List

from openai import OpenAI

from config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL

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
    return """你是一位资深的自媒体内容策划师。
用户会给你一个主题，你需要生成一段两个相关领域专家的对话文稿，要求：

1. 两位专家交替发言，不限制必须是问答的形式，只要把背景、观点讲清楚即可，可以参考小宇宙的问答形式。
2. 内容专业、有深度、信息密度高，避免空话套话，保持对话的自然性，能贴近中国时代背景，给用户提供有价值的洞察，引发用户的思考和共情，从而激发用户的参与度和社会讨论度。
3. 两位专家的发言内容必须相关，不能超出主题范围。
4. 共 8-12 轮对话（即 16-24 段发言）
5. 专家A 偏向"提问者/学习者"视角，提出有价值的疑问。
6. 专家B 偏向"解答者/资深从业者"视角，给出有洞察的回答。
7. 每段发言控制在 30-80 字之间，适合口播节奏，也方便字幕展示。
8. 语言自然口语化，避免书面语和长难句

输出严格的 JSON 数组格式，不要任何额外说明文字、不要 markdown 代码块标记：
[
  {"speaker": "A", "text": "专家A的发言内容"},
  {"speaker": "B", "text": "专家B的发言内容"}
]

speaker 字段只能是 "A" 或 "B"，必须从 A 开始交替。"""


SYSTEM_PROMPT = _load_system_prompt()


def _build_user_prompt(topic: str) -> str:
    return f"主题：{topic}\n\n请生成两位专家的对话文稿。"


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
    """根据主题生成两人对话体文稿。

    Args:
        topic: 博客主题

    Returns:
        对话列表，每项 {"speaker": "A"/"B", "text": "..."}
    """
    if not LLM_API_KEY:
        raise RuntimeError(
            "未配置 LLM_API_KEY，请在 backend/.env 中填入兼容 OpenAI 接口的 API Key"
        )

    client = OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)
    response = client.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(topic)},
        ],
        temperature=0.8,
    )
    content = response.choices[0].message.content or ""
    return _extract_json(content)
