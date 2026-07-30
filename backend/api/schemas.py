"""Pydantic 数据模型。"""
from typing import List, Optional

from pydantic import BaseModel, Field


class DialogueItem(BaseModel):
    speaker: str = Field(..., description="说话人标识，A 或 B")
    text: str = Field(..., description="发言内容")


class GenerateRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=200, description="博客主题")
    template_id: Optional[str] = Field(default="deep_blue", description="封面模板 ID（已废弃保留兼容）")
    episode_number: Optional[int] = Field(default=None, description="期数（如 12 → vol.12），缺省自动递增")
    script: Optional[List[DialogueItem]] = Field(default=None, description="自定义文稿（可选，不传则调用大模型生成）")


class RegenerateRequest(BaseModel):
    task_id: str = Field(..., description="原任务 ID")
    script: List[DialogueItem] = Field(..., min_length=1, description="修改后的对话文稿")
    topic: Optional[str] = Field(default=None, description="修改后的标题（可选，不传则用原标题）")
    episode_number: Optional[int] = Field(default=None, description="期数（可选，不传则从原任务读取）")


class GenerateResponse(BaseModel):
    task_id: str
    topic: str
    script: List[DialogueItem]
    cover_url: str
    video_url: str
    segments: List[dict] = Field(default_factory=list, description="带时间戳的字幕段")


class RegenerateResponse(BaseModel):
    task_id: str
    video_url: str
    segments: List[dict] = Field(default_factory=list)


class TemplateItem(BaseModel):
    id: str
    name: str


class TemplateListResponse(BaseModel):
    templates: List[TemplateItem]


class SelectTopicResponse(BaseModel):
    title: str = Field(..., description="主题标题")
    reason: str = Field(..., description="推荐理由")
    angle: str = Field(..., description="切入角度")


class TimelineEvent(BaseModel):
    emoji: str = Field("", description="事件图标 emoji")
    label: str = Field("", description="事件标签，如「上升」「转折」")
    year: str = Field("", description="年份，如「2015」")
    style: str = Field("up", description="按钮样式：up=绿字金框, down=红字红框")


class KnowledgeCardRequest(BaseModel):
    category: str = Field(..., min_length=1, description="顶部分类名，如「Financial & Fintech」")
    hot_count: int = Field(0, ge=0, description="右上角热度数字")
    company_name: str = Field(..., min_length=1, description="公司/主体名称")
    country: str = Field("", description="国家/地区")
    section_title: str = Field("价值主张", description="小节标题")
    body_text: str = Field("", description="正文段落")
    timeline_events: List[TimelineEvent] = Field(default_factory=list, description="底部时间线事件列表")


class KnowledgeCardResponse(BaseModel):
    card_url: str = Field(..., description="生成的卡片图片 URL")
