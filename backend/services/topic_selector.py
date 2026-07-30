"""主题选择模块：调用 OpenAI 兼容接口，让 AI 根据热点挑选一个热门博客主题。

系统提示词从 .trae/skills/topic-selector/SKILL.md 中动态读取，
每次请求都会重新读取最新内容，用户修改 SKILL.md 后无需重启后端。
"""
import json
import logging
import os
import re
from datetime import datetime
from typing import Dict

import httpx

from config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL

logger = logging.getLogger(__name__)

_SKILL_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "..", ".trae", "skills", "topic-selector", "SKILL.md"
)


def _load_system_prompt() -> str:
    """从 SKILL.md 中读取完整内容作为系统提示词。"""
    try:
        with open(_SKILL_PATH, "r", encoding="utf-8") as f:
            content = f.read()
        
        content = re.sub(r"^---\n.*?\n---\n", "", content, flags=re.DOTALL)
        
        content = re.sub(r"```\n(.*?)\n```", r"\1", content, flags=re.DOTALL)
        
        return content.strip()
    except FileNotFoundError:
        pass

    return """你是一位资深的自媒体热点策划师，擅长把握社会脉搏，挑选有讨论价值的话题。

当前时间：{{CURRENT_TIME}}

请根据当前时间背景，挑选一个适合做播客/短视频的热门主题。要求：

1. **时效性**：如果临近重大节日、社会热点事件，优先选择相关话题。
2. **讨论度**：话题要有争议性或共鸣点，能引发用户讨论和互动。
3. **信息量**：话题要有足够的深度和信息密度，能支撑 1-3 分钟的口播内容。
4. **普适性**：话题要贴近普通人的生活，让大多数人能产生共鸣。
5. **正能量**：避免敏感、低俗或负面话题，传递有价值的洞察。

输出严格的 JSON 格式，不要任何额外说明文字、不要 markdown 代码块标记：
{
  "title": "主题标题",
  "reason": "推荐理由",
  "angle": "切入角度"
}

约束：
- title 长度 10-30 字，简洁有力，适合作为视频标题。
- reason 长度 50-100 字，说明话题的热度和价值。
- angle 长度 10-20 字，明确内容的切入点。"""


def _build_system_prompt() -> str:
    """构建最终的系统提示词，替换 {{CURRENT_TIME}} 为当前时间。"""
    template = _load_system_prompt()
    now = datetime.now()
    time_desc = now.strftime("%Y年%m月%d日 %H:%M")
    return template.replace("{{CURRENT_TIME}}", time_desc)


def _extract_json(content: str) -> Dict[str, str]:
    """从 LLM 返回中提取 JSON 对象。"""
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            raise ValueError(f"LLM 返回内容中未找到 JSON 对象: {content[:200]}")
        data = json.loads(match.group(0))
    
    if not isinstance(data, dict):
        raise ValueError("解析到的 JSON 不是对象")
    
    required_fields = ["title", "reason", "angle"]
    for field in required_fields:
        if field not in data:
            raise ValueError(f"缺少 {field} 字段")
        if not isinstance(data[field], str) or not data[field].strip():
            raise ValueError(f"{field} 字段必须是非空字符串")
        data[field] = data[field].strip()
    
    return data


def select_topic() -> Dict[str, str]:
    """让 AI 根据热点挑选一个热门博客主题。

    Returns:
        主题信息，包含 title、reason、angle 字段
    """
    if not LLM_API_KEY:
        raise RuntimeError(
            "未配置 LLM_API_KEY，请在 backend/.env 中填入兼容 OpenAI 接口的 API Key"
        )

    system_prompt = _build_system_prompt()
    logger.info(f"Loaded topic-selector prompt (first 100 chars): {system_prompt[:100]}")

    api_url = f"{LLM_BASE_URL}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LLM_API_KEY}",
    }
    payload = {
        "model": LLM_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": "请帮我挑选一个适合做播客视频的热门主题。"},
        ],
        "temperature": 0.8,
    }

    with httpx.Client(timeout=30) as client:
        response = client.post(api_url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"] or ""
    return _extract_json(content)
