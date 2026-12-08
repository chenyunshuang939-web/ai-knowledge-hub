import re
from typing import List, Optional

from fastapi import APIRouter, HTTPException

from db import get_db_connection
from routers.categories_tags import list_categories, list_tags
from schemas import (
    ALLOWED_BOOKMARK_STATUSES,
    ALLOWED_CONTENT_TYPES,
    ALLOWED_CURATION_SOURCES,
    ALLOWED_DISPLAY_MODES,
    ALLOWED_REVIEW_STATUSES,
    RagAskRequest,
    RagAskResponse,
    RagStatusResponse,
    RecommendResponse,
    ResourceCreateRequest,
    ResourceItem,
    UrlMetadataRequest,
    UrlMetadataResponse,
)
from services.chunker import sync_resource_chunks
from services.rag_service import ask_rag_grounded, get_rag_status
from services.recommender import ChunkRow, score_and_recommend
from services.url_fetcher import extract_url_metadata, verify_url_accessible

router = APIRouter()


def _format_summary(summary: Optional[str], content: str, display_mode: str) -> str:
    if summary and summary.strip():
        return summary.strip()
    clean = content.strip()
    if clean:
        return clean[:100] + ("..." if len(clean) > 100 else "")
    return "暂无内容介绍，请点击原文链接查看。" if display_mode == "link_only" else ""


def _row_to_resource_item(r) -> ResourceItem:
    return ResourceItem(
        id=r[0],
        title=r[1],
        content=r[2],
        summary=_format_summary(r[3], r[2], r[7]),
        author=r[4],
        source_url=r[5],
        content_type=r[6],
        display_mode=r[7],
        review_status=r[14],
        curation_source=r[15],
        primary_category_id=r[19],
        primary_category_name=r[20],
        tags=list(r[9] or []),
        created_at=r[8].strftime("%Y-%m-%d %H:%M"),
        rating_count=r[10],
        avg_score=r[11],
        my_score=r[12],
        comment_count=r[13],
        bookmark_status=r[16],
        bookmark_note=r[17] or "",
        bookmark_updated_at=r[18].strftime("%Y-%m-%d %H:%M") if r[18] else None,
    )


def _query_resources(
    *,
    resource_id: Optional[int] = None,
    q: Optional[str] = None,
    tag: Optional[str] = None,
    category_id: Optional[int] = None,
    user_id: Optional[int] = None,
    sort: Optional[str] = "latest",
    status: Optional[str] = "published",
    bookmark: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[ResourceItem]:
    keyword_terms = [t for t in re.split(r"\s+", q.strip()) if t][:6] if q and q.strip() else []
    keyword_clauses = []
    keyword_params: List[str] = []
    for term in keyword_terms:
        pat = f"%{term}%"
        keyword_clauses.append(
            """AND (
                r.title ILIKE %s OR r.summary ILIKE %s OR r.raw_content ILIKE %s OR r.author ILIKE %s
                OR EXISTS (
                    SELECT 1 FROM resource_tags rt_kw
                    JOIN tags t_kw ON t_kw.id = rt_kw.tag_id
                    WHERE rt_kw.resource_id = r.id AND t_kw.name ILIKE %s
                )
            )"""
        )
        keyword_params.extend([pat, pat, pat, pat, pat])
    keyword_sql = "\n                  ".join(keyword_clauses)
    tag_name = tag.strip() if tag and tag.strip() else None
    status_filter = None if status == "all" else (status if status in ALLOWED_REVIEW_STATUSES else "published")
    bookmark_filter = bookmark if bookmark in ("all", *ALLOWED_BOOKMARK_STATUSES) else None
    safe_limit = max(1, min(limit, 500))
    safe_offset = max(0, offset)
    order_clause = (
        "COALESCE(rat.avg_score, 0) DESC, COALESCE(rat.rating_count, 0) DESC, r.created_at DESC, r.id DESC"
        if sort == "rating"
        else "ub.updated_at DESC NULLS LAST, r.created_at DESC, r.id DESC"
        if bookmark_filter is not None
        else "r.created_at DESC, r.id DESC"
    )

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT
                    r.id,
                    r.title,
                    r.raw_content,
                    r.summary,
                    COALESCE(r.author, ''),
                    COALESCE(r.source_url, ''),
                    COALESCE(r.content_type, 'article'),
                    COALESCE(r.display_mode, 'full_text'),
                    r.created_at,
                    COALESCE(
                        ARRAY_AGG(t.name ORDER BY t.name) FILTER (WHERE t.name IS NOT NULL),
                        '{{}}'::text[]
                    ) AS tag_names,
                    COALESCE(rat.rating_count, 0) AS rating_count,
                    rat.avg_score,
                    rat.my_score,
                    COALESCE(cmt.comment_count, 0) AS comment_count,
                    COALESCE(r.review_status, 'published') AS review_status,
                    COALESCE(r.curation_source, 'manual') AS curation_source,
                    ub.status AS bookmark_status,
                    COALESCE(ub.note, '') AS bookmark_note,
                    ub.updated_at AS bookmark_updated_at,
                    r.primary_category_id,
                    COALESCE(pc.name, '') AS primary_category_name
                FROM resources r
                LEFT JOIN categories pc ON pc.id = r.primary_category_id
                LEFT JOIN resource_tags rt ON rt.resource_id = r.id
                LEFT JOIN tags t ON t.id = rt.tag_id
                LEFT JOIN (
                    SELECT
                        resource_id,
                        COUNT(*) AS rating_count,
                        ROUND(AVG(score)::numeric, 1)::float AS avg_score,
                        MAX(CASE WHEN user_id = %s THEN score END) AS my_score
                    FROM ratings
                    GROUP BY resource_id
                ) rat ON rat.resource_id = r.id
                LEFT JOIN (
                    SELECT
                        resource_id,
                        COUNT(*) AS comment_count
                    FROM comments
                    GROUP BY resource_id
                ) cmt ON cmt.resource_id = r.id
                LEFT JOIN user_bookmarks ub
                    ON ub.resource_id = r.id
                   AND ub.user_id = %s
                WHERE (%s::integer IS NULL OR r.id = %s)
                  AND (%s::text IS NULL OR COALESCE(r.review_status, 'published') = %s)
                  AND (%s::text IS NULL OR (
                    %s = 'all' AND ub.status IS NOT NULL
                  ) OR ub.status = %s)
                  AND (%s::integer IS NULL OR (
                    r.primary_category_id = %s
                    OR (
                        r.primary_category_id IS NULL
                        AND EXISTS (
                            SELECT 1
                            FROM resource_tags rt_cat
                            JOIN category_tags ct ON ct.tag_id = rt_cat.tag_id
                            WHERE rt_cat.resource_id = r.id AND ct.category_id = %s
                        )
                    )
                ))
                  AND (%s::text IS NULL OR EXISTS (
                    SELECT 1
                    FROM resource_tags rt_tag
                    JOIN tags t_tag ON t_tag.id = rt_tag.tag_id
                    WHERE rt_tag.resource_id = r.id AND t_tag.name = %s
                ))
                  {keyword_sql}
                GROUP BY r.id, pc.name, rat.rating_count, rat.avg_score, rat.my_score, cmt.comment_count, ub.status, ub.note, ub.updated_at
                ORDER BY {order_clause}
                LIMIT %s OFFSET %s
                """,
                (
                    user_id,
                    user_id,
                    resource_id,
                    resource_id,
                    status_filter,
                    status_filter,
                    bookmark_filter,
                    bookmark_filter,
                    bookmark_filter,
                    category_id,
                    category_id,
                    category_id,
                    tag_name,
                    tag_name,
                    *keyword_params,
                    safe_limit,
                    safe_offset,
                ),
            )
            rows = cur.fetchall()
    return [_row_to_resource_item(r) for r in rows]


@router.get("/api/resources/pending-count")
def get_pending_count():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM resources WHERE review_status = 'pending_review'")
            return {"pending_count": cur.fetchone()[0]}


@router.get("/api/resources", response_model=List[ResourceItem])
def list_resources(
    q: Optional[str] = None,
    tag: Optional[str] = None,
    category_id: Optional[int] = None,
    user_id: Optional[int] = None,
    sort: Optional[str] = "latest",
    status: Optional[str] = "published",
    bookmark: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
):
    return _query_resources(
        q=q,
        tag=tag,
        category_id=category_id,
        user_id=user_id,
        sort=sort,
        status=status,
        bookmark=bookmark,
        limit=limit,
        offset=offset,
    )


@router.get("/api/resources/{resource_id}", response_model=ResourceItem)
def get_resource(resource_id: int, user_id: Optional[int] = None):
    items = _query_resources(resource_id=resource_id, user_id=user_id, status="all", limit=1, offset=0)
    if not items:
        raise HTTPException(status_code=404, detail="未找到该内容")
    return items[0]


def _validate_and_normalize_resource(req: ResourceCreateRequest):
    clean_title = req.title.strip()
    clean_content = (req.content or "").strip()
    clean_author = (req.author or "").strip()
    clean_source_url = (req.source_url or "").strip()
    content_type = req.content_type if req.content_type in ALLOWED_CONTENT_TYPES else "article"
    display_mode = req.display_mode if req.display_mode in ALLOWED_DISPLAY_MODES else "full_text"
    review_status = req.review_status if req.review_status in ALLOWED_REVIEW_STATUSES else "published"
    curation_source = req.curation_source if req.curation_source in ALLOWED_CURATION_SOURCES else "manual"

    if not clean_title:
        raise HTTPException(status_code=400, detail="标题不能为空")
    if display_mode == "full_text" and len(re.sub(r"\s+", "", clean_content)) < 10:
        raise HTTPException(status_code=400, detail="站内完整展示模式下，正文内容不能过短或为空")
    if display_mode == "link_only" and not clean_source_url:
        raise HTTPException(status_code=400, detail="仅外链展示模式下，请填写原文链接")
    if clean_source_url and not clean_source_url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="原文链接请以 http:// 或 https:// 开头")

    if req.verify_url and clean_source_url:
        verify_url_accessible(clean_source_url, require_body=(display_mode == "full_text"))

    final_summary = _format_summary(req.summary, clean_content, display_mode)
    clean_tags = list(dict.fromkeys(t.strip() for t in req.tags if t.strip()))
    return (
        clean_title,
        clean_content,
        final_summary,
        clean_author,
        clean_source_url,
        content_type,
        display_mode,
        review_status,
        curation_source,
        clean_tags,
    )


def _sync_resource_tags(cur, resource_id: int, clean_tags: List[str], category_id: Optional[int]):
    cur.execute("DELETE FROM resource_tags WHERE resource_id = %s", (resource_id,))
    for tag_name in clean_tags:
        cur.execute("SELECT id FROM tags WHERE name = %s", (tag_name,))
        existing_tag = cur.fetchone()
        if existing_tag:
            tag_id = existing_tag[0]
        else:
            cur.execute("INSERT INTO tags (name) VALUES (%s) RETURNING id", (tag_name,))
            tag_id = cur.fetchone()[0]
            if category_id is not None:
                cur.execute(
                    "INSERT INTO category_tags (category_id, tag_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (category_id, tag_id),
                )
        cur.execute(
            "INSERT INTO resource_tags (resource_id, tag_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (resource_id, tag_id),
        )


@router.post("/api/resources", response_model=ResourceItem)
def create_resource(req: ResourceCreateRequest):
    (
        clean_title,
        clean_content,
        final_summary,
        clean_author,
        clean_source_url,
        content_type,
        display_mode,
        review_status,
        curation_source,
        clean_tags,
    ) = _validate_and_normalize_resource(req)

    effective_primary_cat_id = (
        req.primary_category_id if req.primary_category_id is not None else req.category_id
    )

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if effective_primary_cat_id is not None:
                cur.execute("SELECT 1 FROM categories WHERE id = %s", (effective_primary_cat_id,))
                if not cur.fetchone():
                    raise HTTPException(status_code=400, detail="所选一级主域不存在")
            cur.execute(
                """INSERT INTO resources
                   (title, raw_content, summary, author, source_url, content_type, display_mode, review_status, curation_source, primary_category_id, tags)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                   RETURNING id, created_at""",
                (
                    clean_title,
                    clean_content,
                    final_summary,
                    clean_author,
                    clean_source_url,
                    content_type,
                    display_mode,
                    review_status,
                    curation_source,
                    effective_primary_cat_id,
                    clean_tags,
                ),
            )
            row = cur.fetchone()
            resource_id = row[0]
            _sync_resource_tags(cur, resource_id, clean_tags, effective_primary_cat_id)
            sync_resource_chunks(cur, resource_id)
        conn.commit()

    return get_resource(resource_id)


@router.put("/api/resources/{resource_id}", response_model=ResourceItem)
def update_resource(resource_id: int, req: ResourceCreateRequest, user_id: Optional[int] = None):
    (
        clean_title,
        clean_content,
        final_summary,
        clean_author,
        clean_source_url,
        content_type,
        display_mode,
        review_status,
        curation_source,
        clean_tags,
    ) = _validate_and_normalize_resource(req)

    effective_primary_cat_id = (
        req.primary_category_id if req.primary_category_id is not None else req.category_id
    )

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if effective_primary_cat_id is not None:
                cur.execute("SELECT 1 FROM categories WHERE id = %s", (effective_primary_cat_id,))
                if not cur.fetchone():
                    raise HTTPException(status_code=400, detail="所选一级主域不存在")
            cur.execute(
                """UPDATE resources
                   SET title = %s,
                       raw_content = %s,
                       summary = %s,
                       author = %s,
                       source_url = %s,
                       content_type = %s,
                       display_mode = %s,
                       review_status = %s,
                       curation_source = %s,
                       primary_category_id = %s,
                       tags = %s
                   WHERE id = %s
                   RETURNING created_at""",
                (
                    clean_title,
                    clean_content,
                    final_summary,
                    clean_author,
                    clean_source_url,
                    content_type,
                    display_mode,
                    review_status,
                    curation_source,
                    effective_primary_cat_id,
                    clean_tags,
                    resource_id,
                ),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="未找到该内容")
            _sync_resource_tags(cur, resource_id, clean_tags, effective_primary_cat_id)
            sync_resource_chunks(cur, resource_id)
        conn.commit()

    return get_resource(resource_id, user_id=user_id)


@router.post("/api/resources/{resource_id}/approve", response_model=ResourceItem)
def approve_resource(resource_id: int, verify_url: bool = False, user_id: Optional[int] = None):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT COALESCE(source_url, ''), COALESCE(display_mode, 'full_text')
                   FROM resources WHERE id = %s""",
                (resource_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="未找到该内容")

            source_url, display_mode = row[0], row[1]
            if verify_url and source_url:
                verify_url_accessible(source_url, require_body=(display_mode == "full_text"))

            cur.execute(
                "UPDATE resources SET review_status = 'published' WHERE id = %s",
                (resource_id,),
            )
            sync_resource_chunks(cur, resource_id)
        conn.commit()

    return get_resource(resource_id, user_id=user_id)


@router.delete("/api/resources/{resource_id}")
def delete_resource(resource_id: int):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM resources WHERE id = %s RETURNING id", (resource_id,))
            deleted = cur.fetchone()
            if deleted:
                cur.execute("""
                    DELETE FROM tags t
                    WHERE NOT EXISTS (SELECT 1 FROM resource_tags rt WHERE rt.tag_id = t.id)
                      AND NOT EXISTS (SELECT 1 FROM category_tags ct WHERE ct.tag_id = t.id)
                """)
        conn.commit()

    if not deleted:
        raise HTTPException(status_code=404, detail="未找到该文章")
    return {"message": "删除成功", "id": resource_id}


@router.get("/api/chunks/stats")
def get_chunk_stats():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM resources WHERE COALESCE(review_status, 'published') = 'published'"
            )
            published_resources = cur.fetchone()[0]
            cur.execute(
                """
                SELECT COUNT(*), COUNT(DISTINCT rc.resource_id)
                FROM resource_chunks rc
                JOIN resources r ON r.id = rc.resource_id
                WHERE COALESCE(r.review_status, 'published') = 'published'
                """
            )
            total_chunks, indexed_resources = cur.fetchone()
    return {
        "published_resources": published_resources,
        "indexed_resources": indexed_resources,
        "total_chunks": total_chunks,
    }


def _load_published_chunks() -> List[ChunkRow]:
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT rc.id, rc.resource_id, rc.chunk_index, rc.heading, rc.content, rc.search_text
                FROM resource_chunks rc
                JOIN resources r ON r.id = rc.resource_id
                WHERE COALESCE(r.review_status, 'published') = 'published'
                ORDER BY rc.resource_id ASC, rc.chunk_index ASC
                """
            )
            return [
                ChunkRow(
                    chunk_id=row[0],
                    resource_id=row[1],
                    chunk_index=row[2],
                    heading=row[3],
                    content=row[4],
                    search_text=row[5],
                )
                for row in cur.fetchall()
            ]


@router.get("/api/recommend", response_model=RecommendResponse)
def recommend_for_dilemma(
    q: str,
    user_id: Optional[int] = None,
    mode: str = "hybrid",
    limit: int = 5,
):
    clean_q = q.strip()
    if not clean_q:
        raise HTTPException(status_code=400, detail="请输入你想解决的困惑或问题")

    resources = list_resources(user_id=user_id, status="published", limit=500, offset=0)
    all_tags = list_tags()
    tags_meta = {t.name: t.description for t in all_tags}
    tag_to_categories = {t.name: t.category_names for t in all_tags}
    chunks = _load_published_chunks() if mode != "doc_only" else []

    return score_and_recommend(
        clean_q,
        resources,
        tags_meta,
        chunks=chunks,
        tag_to_categories=tag_to_categories,
        mode=mode,
        limit=limit,
    )


@router.get("/api/rag/status", response_model=RagStatusResponse)
def rag_status():
    return get_rag_status()


@router.post("/api/rag/ask", response_model=RagAskResponse)
def rag_ask(req: RagAskRequest):
    clean_q = req.query.strip()
    if not clean_q:
        raise HTTPException(status_code=400, detail="请输入你想解决的困惑或问题")

    resources = list_resources(user_id=req.user_id, status="published", limit=500, offset=0)
    all_tags = list_tags()
    tags_meta = {t.name: t.description for t in all_tags}
    tag_to_categories = {t.name: t.category_names for t in all_tags}
    chunks = _load_published_chunks()
    return ask_rag_grounded(
        clean_q,
        resources,
        tags_meta,
        chunks,
        tag_to_categories=tag_to_categories,
        top_k=req.top_k,
    )


@router.post("/api/metadata/fetch", response_model=UrlMetadataResponse)
def fetch_url_metadata(req: UrlMetadataRequest):
    categories_ctx = None
    tags_ctx = None
    if req.ai_enrich:
        categories_ctx = [
            {"id": c.id, "name": c.name, "description": c.description}
            for c in list_categories()
        ]
        tags_ctx = [
            {"id": t.id, "name": t.name, "description": t.description, "category_names": t.category_names}
            for t in list_tags()
        ]
    return extract_url_metadata(
        req.url,
        use_jina_fallback=req.use_jina_fallback,
        ai_enrich=req.ai_enrich,
        categories=categories_ctx,
        tags=tags_ctx,
    )
