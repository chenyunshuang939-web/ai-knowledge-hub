import re
from typing import List, Optional

from fastapi import APIRouter, HTTPException

from db import get_db_connection
from routers.categories_tags import list_tags
from routers.interactions import fetch_rating_summary
from schemas import (
    ALLOWED_CONTENT_TYPES,
    ALLOWED_CURATION_SOURCES,
    ALLOWED_DISPLAY_MODES,
    ALLOWED_REVIEW_STATUSES,
    RecommendResponse,
    ResourceCreateRequest,
    ResourceItem,
    UrlMetadataRequest,
    UrlMetadataResponse,
)
from services.recommender import score_and_recommend
from services.url_fetcher import extract_url_metadata, verify_url_accessible

router = APIRouter()


def _format_summary(summary: Optional[str], content: str, display_mode: str) -> str:
    if summary and summary.strip():
        return summary.strip()
    clean = content.strip()
    if clean:
        return clean[:100] + ("..." if len(clean) > 100 else "")
    return "暂无内容介绍，请点击原文链接查看。" if display_mode == "link_only" else ""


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
    limit: int = 100,
    offset: int = 0,
):
    keyword = f"%{q.strip()}%" if q and q.strip() else None
    tag_name = tag.strip() if tag and tag.strip() else None
    status_filter = None if status == "all" else (status if status in ALLOWED_REVIEW_STATUSES else "published")
    safe_limit = max(1, min(limit, 500))
    safe_offset = max(0, offset)
    order_clause = (
        "COALESCE(rat.avg_score, 0) DESC, COALESCE(rat.rating_count, 0) DESC, r.created_at DESC, r.id DESC"
        if sort == "rating"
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
                    COALESCE(r.curation_source, 'manual') AS curation_source
                FROM resources r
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
                WHERE (%s::text IS NULL OR COALESCE(r.review_status, 'published') = %s)
                  AND (%s::integer IS NULL OR EXISTS (
                    SELECT 1
                    FROM resource_tags rt_cat
                    JOIN category_tags ct ON ct.tag_id = rt_cat.tag_id
                    WHERE rt_cat.resource_id = r.id AND ct.category_id = %s
                ))
                  AND (%s::text IS NULL OR EXISTS (
                    SELECT 1
                    FROM resource_tags rt_tag
                    JOIN tags t_tag ON t_tag.id = rt_tag.tag_id
                    WHERE rt_tag.resource_id = r.id AND t_tag.name = %s
                ))
                  AND (%s::text IS NULL OR r.title ILIKE %s OR r.summary ILIKE %s OR r.raw_content ILIKE %s OR r.author ILIKE %s)
                GROUP BY r.id, rat.rating_count, rat.avg_score, rat.my_score, cmt.comment_count
                ORDER BY {order_clause}
                LIMIT %s OFFSET %s
                """,
                (
                    user_id,
                    status_filter,
                    status_filter,
                    category_id,
                    category_id,
                    tag_name,
                    tag_name,
                    keyword,
                    keyword,
                    keyword,
                    keyword,
                    keyword,
                    safe_limit,
                    safe_offset,
                ),
            )
            rows = cur.fetchall()

    return [
        ResourceItem(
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
            tags=list(r[9] or []),
            created_at=r[8].strftime("%Y-%m-%d %H:%M"),
            rating_count=r[10],
            avg_score=r[11],
            my_score=r[12],
            comment_count=r[13],
        )
        for r in rows
    ]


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

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO resources
                   (title, raw_content, summary, author, source_url, content_type, display_mode, review_status, curation_source, tags)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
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
                    clean_tags,
                ),
            )
            row = cur.fetchone()
            resource_id, created_at = row[0], row[1]
            _sync_resource_tags(cur, resource_id, clean_tags, req.category_id)
        conn.commit()

    return ResourceItem(
        id=resource_id,
        title=clean_title,
        content=clean_content,
        summary=final_summary,
        author=clean_author,
        source_url=clean_source_url,
        content_type=content_type,
        display_mode=display_mode,
        review_status=review_status,
        curation_source=curation_source,
        tags=clean_tags,
        created_at=created_at.strftime("%Y-%m-%d %H:%M"),
        rating_count=0,
        avg_score=None,
        my_score=None,
        comment_count=0,
    )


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

    with get_db_connection() as conn:
        with conn.cursor() as cur:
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
                    clean_tags,
                    resource_id,
                ),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="未找到该内容")
            created_at = row[0]
            _sync_resource_tags(cur, resource_id, clean_tags, req.category_id)
            rating_summary = fetch_rating_summary(cur, resource_id, user_id)
            cur.execute("SELECT COUNT(*) FROM comments WHERE resource_id = %s", (resource_id,))
            comment_count = cur.fetchone()[0]
        conn.commit()

    return ResourceItem(
        id=resource_id,
        title=clean_title,
        content=clean_content,
        summary=final_summary,
        author=clean_author,
        source_url=clean_source_url,
        content_type=content_type,
        display_mode=display_mode,
        review_status=review_status,
        curation_source=curation_source,
        tags=clean_tags,
        created_at=created_at.strftime("%Y-%m-%d %H:%M"),
        rating_count=rating_summary.rating_count,
        avg_score=rating_summary.avg_score,
        my_score=rating_summary.my_score,
        comment_count=comment_count,
    )


@router.post("/api/resources/{resource_id}/approve", response_model=ResourceItem)
def approve_resource(resource_id: int, verify_url: bool = False, user_id: Optional[int] = None):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT id, title, raw_content, summary, COALESCE(author, ''),
                          COALESCE(source_url, ''), COALESCE(content_type, 'article'),
                          COALESCE(display_mode, 'full_text'), COALESCE(curation_source, 'manual'),
                          created_at
                   FROM resources WHERE id = %s""",
                (resource_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="未找到该内容")

            source_url, display_mode = row[5], row[7]
            if verify_url and source_url:
                verify_url_accessible(source_url, require_body=(display_mode == "full_text"))

            cur.execute(
                "UPDATE resources SET review_status = 'published' WHERE id = %s",
                (resource_id,),
            )
            cur.execute(
                """SELECT COALESCE(ARRAY_AGG(t.name ORDER BY t.name), '{}'::text[])
                   FROM resource_tags rt JOIN tags t ON t.id = rt.tag_id
                   WHERE rt.resource_id = %s""",
                (resource_id,),
            )
            tags = list(cur.fetchone()[0] or [])
            rating_summary = fetch_rating_summary(cur, resource_id, user_id)
            cur.execute("SELECT COUNT(*) FROM comments WHERE resource_id = %s", (resource_id,))
            comment_count = cur.fetchone()[0]
        conn.commit()

    return ResourceItem(
        id=row[0],
        title=row[1],
        content=row[2],
        summary=_format_summary(row[3], row[2], display_mode),
        author=row[4],
        source_url=source_url,
        content_type=row[6],
        display_mode=display_mode,
        review_status="published",
        curation_source=row[8],
        tags=tags,
        created_at=row[9].strftime("%Y-%m-%d %H:%M"),
        rating_count=rating_summary.rating_count,
        avg_score=rating_summary.avg_score,
        my_score=rating_summary.my_score,
        comment_count=comment_count,
    )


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


@router.get("/api/recommend", response_model=RecommendResponse)
def recommend_for_dilemma(q: str, user_id: Optional[int] = None, limit: int = 5):
    clean_q = q.strip()
    if not clean_q:
        raise HTTPException(status_code=400, detail="请输入你想解决的困惑或问题")

    resources = list_resources(user_id=user_id, status="published", limit=500, offset=0)
    tags_meta = {t.name: t.description for t in list_tags()}
    return score_and_recommend(clean_q, resources, tags_meta, limit=limit)


@router.post("/api/metadata/fetch", response_model=UrlMetadataResponse)
def fetch_url_metadata(req: UrlMetadataRequest):
    return extract_url_metadata(req.url)
