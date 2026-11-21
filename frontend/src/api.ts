import type { ContentType } from './types';

export const API_BASE =
  (import.meta.env.VITE_API_BASE as string | undefined) || 'http://localhost:8000/api';

export const STORAGE_USER_KEY = 'ai_hub_user_id';

export const CONTENT_TYPE_LABELS: Record<ContentType, string> = {
  article: '文章',
  answer: '精选回答',
  video: '视频',
  idea: '想法',
};

export async function requestJson<T>(
  path: string,
  init?: RequestInit,
  fallbackError?: string
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    let detail = '';
    try {
      const errData = (await res.json()) as { detail?: string };
      detail = errData.detail || '';
    } catch {
      // ignore non-JSON error responses
    }
    throw new Error(detail || fallbackError || `请求失败（HTTP ${res.status}）`);
  }
  return (await res.json()) as T;
}
