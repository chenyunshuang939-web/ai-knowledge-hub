from typing import List, Optional

from pydantic import BaseModel

ALLOWED_CONTENT_TYPES = {"article", "answer", "video", "idea"}
ALLOWED_DISPLAY_MODES = {"full_text", "link_only"}
ALLOWED_REVIEW_STATUSES = {"published", "pending_review"}
ALLOWED_CURATION_SOURCES = {"manual", "workflow", "ai_draft"}
ALLOWED_BOOKMARK_STATUSES = {"to_read", "done"}


class CategoryItem(BaseModel):
    id: int
    name: str
    description: str
    sort_order: int
    tag_count: int
    resource_count: int


class CategoryCreateRequest(BaseModel):
    name: str
    description: Optional[str] = ""


class TagItem(BaseModel):
    id: int
    name: str
    description: str
    resource_count: int
    category_ids: List[int]
    category_names: List[str]


class TagCategoryAssignRequest(BaseModel):
    category_ids: List[int]


class TagUpdateRequest(BaseModel):
    description: str = ""


class TagCreateRequest(BaseModel):
    name: str
    description: Optional[str] = ""
    category_ids: List[int] = []


class UserItem(BaseModel):
    id: int
    username: str
    display_name: str


class UserCreateRequest(BaseModel):
    username: str


class RatingUpsertRequest(BaseModel):
    user_id: int
    score: int


class RatingSummary(BaseModel):
    resource_id: int
    rating_count: int
    avg_score: Optional[float]
    my_score: Optional[int]


class CommentItem(BaseModel):
    id: int
    resource_id: int
    user_id: int
    author_name: str
    content: str
    created_at: str


class CommentCreateRequest(BaseModel):
    user_id: int
    content: str


class BookmarkUpsertRequest(BaseModel):
    user_id: int
    status: str = "to_read"
    note: str = ""


class BookmarkSummary(BaseModel):
    resource_id: int
    bookmark_status: Optional[str] = None
    bookmark_note: str = ""
    bookmark_updated_at: Optional[str] = None


class BookmarkCounts(BaseModel):
    total: int
    to_read: int
    done: int


class ResourceItem(BaseModel):
    id: int
    title: str
    content: str
    summary: str
    author: str
    source_url: str
    content_type: str
    display_mode: str
    review_status: str
    curation_source: str
    primary_category_id: Optional[int] = None
    primary_category_name: str = ""
    tags: List[str]
    created_at: str
    rating_count: int
    avg_score: Optional[float]
    my_score: Optional[int]
    comment_count: int
    bookmark_status: Optional[str] = None
    bookmark_note: str = ""
    bookmark_updated_at: Optional[str] = None


class ResourceCreateRequest(BaseModel):
    title: str
    content: Optional[str] = ""
    summary: Optional[str] = ""
    author: Optional[str] = ""
    source_url: Optional[str] = ""
    content_type: str = "article"
    display_mode: str = "full_text"
    review_status: str = "published"
    curation_source: str = "manual"
    tags: List[str] = []
    primary_category_id: Optional[int] = None
    category_id: Optional[int] = None
    verify_url: bool = False


class ChunkSnippet(BaseModel):
    chunk_id: int
    chunk_index: int
    heading: str
    snippet: str


class RecommendItem(BaseModel):
    resource: ResourceItem
    score: float
    match_reasons: List[str]
    matched_chunks: List[ChunkSnippet] = []


class RecommendResponse(BaseModel):
    query: str
    recommended_tags: List[str]
    items: List[RecommendItem]
    retrieval_mode: str = "hybrid_chunk_rrf"
    low_confidence: bool = False
    notice: str = ""
    refused: bool = False
    refusal_message: str = ""


class UrlMetadataRequest(BaseModel):
    url: str
    use_jina_fallback: bool = True
    ai_enrich: bool = False


class UrlMetadataResponse(BaseModel):
    url: str
    title: str
    author: str
    summary: str
    suggested_content_type: str
    content: str
    content_valid: bool
    content_warning: str
    extraction_method: str = "html_parser"
    suggested_primary_category_id: Optional[int] = None
    suggested_primary_category_name: str = ""
    suggested_tags: List[str] = []
    ai_enriched: bool = False


class RssSourceCreateRequest(BaseModel):
    name: str
    feed_url: str
    default_primary_category_id: Optional[int] = None
    default_tags: List[str] = []


class RssSourceItem(BaseModel):
    id: int
    name: str
    feed_url: str
    default_primary_category_id: Optional[int] = None
    default_primary_category_name: str = ""
    default_tags: List[str] = []
    enabled: bool = True
    last_fetched_at: Optional[str] = None
    last_status: str = ""


class FeedSyncRequest(BaseModel):
    limit: int = 3
    ai_enrich: bool = True


class FeedSyncEntryResult(BaseModel):
    title: str
    url: str
    status: str
    resource_id: Optional[int] = None
    extraction_method: str = ""
    detail: str = ""


class FeedSyncResponse(BaseModel):
    feed_id: Optional[int] = None
    feed_name: str = ""
    fetched: int = 0
    inserted_pending: int = 0
    skipped_duplicate: int = 0
    failed: int = 0
    entries: List[FeedSyncEntryResult] = []


class RagStatusResponse(BaseModel):
    configured: bool
    model: str
    base_url: str


class RagAskRequest(BaseModel):
    query: str
    user_id: Optional[int] = None
    top_k: int = 5


class RagCitation(BaseModel):
    citation_index: int
    resource_id: int
    title: str
    author: str
    source_url: str
    display_mode: str
    chunk_id: Optional[int] = None
    heading: str = ""
    quote: str = ""


class RagActionItem(BaseModel):
    title: str
    detail: str
    citation_indices: List[int]


class RagAskResponse(BaseModel):
    query: str
    refused: bool
    refusal_reason: str = ""
    summary: str = ""
    action_items: List[RagActionItem] = []
    citations: List[RagCitation] = []
    recommended_tags: List[str] = []
    model: str = ""
    latency_ms: int = 0
