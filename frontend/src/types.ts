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
  template_id?: string;
}

export interface RegenerateRequest {
  task_id: string;
  script: DialogueItem[];
  topic?: string;
}

export interface SelectTopicResponse {
  title: string;
  reason: string;
  angle: string;
}
