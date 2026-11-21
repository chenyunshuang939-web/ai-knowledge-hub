export interface CategoryItem {
  id: number;
  name: string;
  description: string;
  sort_order: number;
  tag_count: number;
  resource_count: number;
}

export interface TagItem {
  id: number;
  name: string;
  description: string;
  resource_count: number;
  category_ids: number[];
  category_names: string[];
}

export type ContentType = 'article' | 'answer' | 'video' | 'idea';
export type DisplayMode = 'full_text' | 'link_only';

export interface UserItem {
  id: number;
  username: string;
  display_name: string;
}

export interface RatingSummary {
  resource_id: number;
  rating_count: number;
  avg_score: number | null;
  my_score: number | null;
}

export interface UrlMetadataResponse {
  url: string;
  title: string;
  author: string;
  summary: string;
  suggested_content_type: ContentType;
  content: string;
  content_valid: boolean;
  content_warning: string;
}

export interface CommentItem {
  id: number;
  resource_id: number;
  user_id: number;
  author_name: string;
  content: string;
  created_at: string;
}

export interface ResourceItem {
  id: number;
  title: string;
  content: string;
  summary: string;
  author: string;
  source_url: string;
  content_type: ContentType;
  display_mode: DisplayMode;
  tags: string[];
  created_at: string;
  rating_count: number;
  avg_score: number | null;
  my_score: number | null;
  comment_count: number;
}
