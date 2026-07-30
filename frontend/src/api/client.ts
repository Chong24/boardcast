import axios from 'axios';
import type {
  GenerateRequest,
  GenerateResponse,
  RegenerateRequest,
  RegenerateResponse,
  SelectTopicResponse,
  TemplateItem,
} from '../types';

const api = axios.create({
  baseURL: '/api',
  timeout: 600000,
});

export async function fetchTemplates(): Promise<TemplateItem[]> {
  const res = await api.get<{ templates: TemplateItem[] }>('/templates');
  return res.data.templates;
}

export async function generateVideo(req: GenerateRequest): Promise<GenerateResponse> {
  const res = await api.post<GenerateResponse>('/generate', req);
  return res.data;
}

export async function generateDemoVideo(episodeNumber?: number): Promise<GenerateResponse> {
  const params = episodeNumber ? { episode_number: episodeNumber } : {};
  const res = await api.post<GenerateResponse>('/generate-demo', params);
  return res.data;
}

export async function generateDemoWithCover(
  coverFile: File,
  topic?: string,
): Promise<GenerateResponse> {
  const formData = new FormData();
  formData.append('cover_image', coverFile);
  if (topic) formData.append('topic', topic);
  const res = await api.post<GenerateResponse>('/generate-demo-with-cover', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return res.data;
}

export async function generateVideoWithCover(
  topic: string,
  episodeNumber: number | undefined,
  coverFile: File,
): Promise<GenerateResponse> {
  const formData = new FormData();
  formData.append('topic', topic);
  if (episodeNumber) formData.append('episode_number', String(episodeNumber));
  formData.append('cover_image', coverFile);
  const res = await api.post<GenerateResponse>('/generate-with-cover', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return res.data;
}

export async function regenerateVideo(req: RegenerateRequest): Promise<RegenerateResponse> {
  const res = await api.post<RegenerateResponse>('/regenerate', req);
  return res.data;
}

export async function changeCover(
  taskId: string,
  coverFile: File,
): Promise<RegenerateResponse> {
  const formData = new FormData();
  formData.append('task_id', taskId);
  formData.append('cover_image', coverFile);
  const res = await api.post<RegenerateResponse>('/change-cover', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return res.data;
}

export async function selectTopic(): Promise<SelectTopicResponse> {
  const res = await api.post<SelectTopicResponse>('/select-topic');
  return res.data;
}
