"""Pydantic 数据模型。"""
from typing import List, Optional

from pydantic import BaseModel, Field


class DialogueItem(BaseModel):
    speaker: str = Field(..., description="说话人标识，A 或 B")
    text: str = Field(..., description="发言内容")


class GenerateRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=200, description="博客主题")
    template_id: Optional[str] = Field(default="deep_blue", description="封面模板 ID")


class RegenerateRequest(BaseModel):
    task_id: str = Field(..., description="原任务 ID")
    script: List[DialogueItem] = Field(..., min_length=1, description="修改后的对话文稿")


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
