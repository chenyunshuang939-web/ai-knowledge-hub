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
  extraction_method: string;
  suggested_primary_category_id: number | null;
  suggested_primary_category_name: string;
  suggested_tags: string[];
  ai_enriched: boolean;
}

export interface RssSourceItem {
  id: number;
  name: string;
  feed_url: string;
  default_primary_category_id: number | null;
  default_primary_category_name: string;
  default_tags: string[];
  enabled: boolean;
  last_fetched_at: string | null;
  last_status: string;
}

export interface FeedSyncEntryResult {
  title: string;
  url: string;
  status: string;
  resource_id: number | null;
  extraction_method: string;
  detail: string;
}

export interface FeedSyncResponse {
  feed_id: number | null;
  feed_name: string;
  fetched: number;
  inserted_pending: number;
  skipped_duplicate: number;
  failed: number;
  entries: FeedSyncEntryResult[];
}

export interface CommentItem {
  id: number;
  resource_id: number;
  user_id: number;
  author_name: string;
  content: string;
  created_at: string;
}

export type ReviewStatus = 'published' | 'pending_review';
export type CurationSource = 'manual' | 'workflow' | 'ai_draft';
export type BookmarkStatus = 'to_read' | 'done';
export type BookmarkFilter = 'none' | 'all' | 'to_read' | 'done';

export interface BookmarkSummary {
  resource_id: number;
  bookmark_status: BookmarkStatus | null;
  bookmark_note: string;
  bookmark_updated_at: string | null;
}

export interface BookmarkCounts {
  total: number;
  to_read: number;
  done: number;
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
  review_status: ReviewStatus;
  curation_source: CurationSource;
  primary_category_id: number | null;
  primary_category_name: string;
  tags: string[];
  created_at: string;
  rating_count: number;
  avg_score: number | null;
  my_score: number | null;
  comment_count: number;
  bookmark_status: BookmarkStatus | null;
  bookmark_note: string;
  bookmark_updated_at: string | null;
}

export interface ChunkSnippet {
  chunk_id: number;
  chunk_index: number;
  heading: string;
  snippet: string;
}

export interface RecommendItem {
  resource: ResourceItem;
  score: number;
  match_reasons: string[];
  matched_chunks: ChunkSnippet[];
}

export interface RecommendResponse {
  query: string;
  recommended_tags: string[];
  items: RecommendItem[];
  retrieval_mode: string;
  low_confidence: boolean;
  notice: string;
  refused: boolean;
  refusal_message: string;
}

export interface RagStatusResponse {
  configured: boolean;
  model: string;
  base_url: string;
}

export interface RagCitation {
  citation_index: number;
  resource_id: number;
  title: string;
  author: string;
  source_url: string;
  display_mode: DisplayMode;
  chunk_id: number | null;
  heading: string;
  quote: string;
}

export interface RagActionItem {
  title: string;
  detail: string;
  citation_indices: number[];
}

export interface RagAskResponse {
  query: string;
  refused: boolean;
  refusal_reason: string;
  summary: string;
  action_items: RagActionItem[];
  citations: RagCitation[];
  recommended_tags: string[];
  model: string;
  latency_ms: number;
}
