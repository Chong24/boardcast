export interface DialogueItem {
  speaker: string;
  text: string;
}

export interface SubtitleSegment {
  speaker: string;
  text: string;
  start: number;
  end: number;
}

export interface TemplateItem {
  id: string;
  name: string;
}

export interface GenerateResponse {
  task_id: string;
  topic: string;
  script: DialogueItem[];
  cover_url: string;
  video_url: string;
  segments: SubtitleSegment[];
}

export interface RegenerateResponse {
  task_id: string;
  video_url: string;
  segments: SubtitleSegment[];
}

export interface GenerateRequest {
  topic: string;
  template_id?: string;       // 兼容旧字段，已废弃
  episode_number?: number;    // 期数（如 12 → vol.12）
  script?: DialogueItem[];    // 自定义文稿（可选，不传则调用大模型生成）
}

export interface RegenerateRequest {
  task_id: string;
  script: DialogueItem[];
  topic?: string;
  episode_number?: number;   // 期数（可选，不传则从原任务读取）
}

export interface SelectTopicResponse {
  title: string;
  reason: string;
  angle: string;
}
