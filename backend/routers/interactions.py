from typing import List, Optional

from fastapi import APIRouter, HTTPException

from db import get_db_connection
from schemas import (
    ALLOWED_BOOKMARK_STATUSES,
    BookmarkCounts,
    BookmarkSummary,
    BookmarkUpsertRequest,
    CommentCreateRequest,
    CommentItem,
    RatingSummary,
    RatingUpsertRequest,
)

router = APIRouter()


def fetch_bookmark_summary(cur, resource_id: int, user_id: Optional[int]) -> BookmarkSummary:
    if user_id is None:
        return BookmarkSummary(resource_id=resource_id)
    cur.execute(
        """
        SELECT status, COALESCE(note, ''), updated_at
        FROM user_bookmarks
        WHERE resource_id = %s AND user_id = %s
        """,
        (resource_id, user_id),
    )
    row = cur.fetchone()
    if not row:
        return BookmarkSummary(resource_id=resource_id)
    return BookmarkSummary(
        resource_id=resource_id,
        bookmark_status=row[0],
        bookmark_note=row[1],
        bookmark_updated_at=row[2].strftime("%Y-%m-%d %H:%M") if row[2] else None,
    )


def fetch_rating_summary(cur, resource_id: int, user_id: Optional[int]) -> RatingSummary:
    cur.execute(
        """
        SELECT
            COUNT(*) AS rating_count,
            ROUND(AVG(score)::numeric, 1)::float AS avg_score,
            MAX(CASE WHEN user_id = %s THEN score END) AS my_score
        FROM ratings
        WHERE resource_id = %s
        """,
        (user_id, resource_id),
    )
    row = cur.fetchone()
    return RatingSummary(
        resource_id=resource_id,
        rating_count=row[0],
        avg_score=row[1],
        my_score=row[2],
    )


@router.put("/api/resources/{resource_id}/rating", response_model=RatingSummary)
def upsert_rating(resource_id: int, req: RatingUpsertRequest):
    if req.score < 1 or req.score > 5:
        raise HTTPException(status_code=400, detail="评分必须是 1 到 5 之间的整数")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM resources WHERE id = %s", (resource_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="未找到该内容")
            cur.execute("SELECT 1 FROM users WHERE id = %s", (req.user_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="未找到该用户")

            cur.execute(
                """
                INSERT INTO ratings (resource_id, user_id, score)
                VALUES (%s, %s, %s)
                ON CONFLICT (resource_id, user_id)
                DO UPDATE SET score = EXCLUDED.score, updated_at = CURRENT_TIMESTAMP
                """,
                (resource_id, req.user_id, req.score),
            )
            summary = fetch_rating_summary(cur, resource_id, req.user_id)
        conn.commit()
    return summary


@router.delete("/api/resources/{resource_id}/rating", response_model=RatingSummary)
def delete_rating(resource_id: int, user_id: int):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM resources WHERE id = %s", (resource_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="未找到该内容")
            cur.execute(
                "DELETE FROM ratings WHERE resource_id = %s AND user_id = %s",
                (resource_id, user_id),
            )
            summary = fetch_rating_summary(cur, resource_id, user_id)
        conn.commit()
    return summary


@router.get("/api/resources/{resource_id}/comments", response_model=List[CommentItem])
def list_comments(resource_id: int):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM resources WHERE id = %s", (resource_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="未找到该内容")
            cur.execute(
                """
                SELECT
                    c.id,
                    c.resource_id,
                    c.user_id,
                    COALESCE(NULLIF(u.display_name, ''), u.username) AS author_name,
                    c.content,
                    c.created_at
                FROM comments c
                JOIN users u ON u.id = c.user_id
                WHERE c.resource_id = %s
                ORDER BY c.created_at DESC, c.id DESC
                """,
                (resource_id,),
            )
            rows = cur.fetchall()

    return [
        CommentItem(
            id=r[0],
            resource_id=r[1],
            user_id=r[2],
            author_name=r[3],
            content=r[4],
            created_at=r[5].strftime("%Y-%m-%d %H:%M"),
        )
        for r in rows
    ]


@router.post("/api/resources/{resource_id}/comments", response_model=CommentItem)
def create_comment(resource_id: int, req: CommentCreateRequest):
    clean_content = req.content.strip()
    if not clean_content:
        raise HTTPException(status_code=400, detail="评论内容不能为空")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM resources WHERE id = %s", (resource_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="未找到该内容")
            cur.execute(
                "SELECT COALESCE(NULLIF(display_name, ''), username) FROM users WHERE id = %s",
                (req.user_id,),
            )
            user_row = cur.fetchone()
            if not user_row:
                raise HTTPException(status_code=404, detail="未找到该用户")
            author_name = user_row[0]

            cur.execute(
                """
                INSERT INTO comments (resource_id, user_id, content)
                VALUES (%s, %s, %s)
                RETURNING id, created_at
                """,
                (resource_id, req.user_id, clean_content),
            )
            row = cur.fetchone()
        conn.commit()

    return CommentItem(
        id=row[0],
        resource_id=resource_id,
        user_id=req.user_id,
        author_name=author_name,
        content=clean_content,
        created_at=row[1].strftime("%Y-%m-%d %H:%M"),
    )


@router.delete("/api/comments/{comment_id}")
def delete_comment(comment_id: int, user_id: Optional[int] = None):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT user_id FROM comments WHERE id = %s", (comment_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="未找到该评论")
            if user_id is not None and row[0] != user_id:
                raise HTTPException(status_code=403, detail="只能删除自己发表的评论")
            cur.execute("DELETE FROM comments WHERE id = %s", (comment_id,))
        conn.commit()
    return {"message": "评论已删除", "id": comment_id}


@router.get("/api/bookmarks/summary", response_model=BookmarkCounts)
def get_bookmark_counts(user_id: Optional[int] = None):
    if user_id is None:
        return BookmarkCounts(total=0, to_read=0, done=0)
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE status = 'to_read') AS to_read,
                    COUNT(*) FILTER (WHERE status = 'done') AS done
                FROM user_bookmarks
                WHERE user_id = %s
                """,
                (user_id,),
            )
            row = cur.fetchone()
    return BookmarkCounts(total=row[0], to_read=row[1], done=row[2])


@router.put("/api/resources/{resource_id}/bookmark", response_model=BookmarkSummary)
def upsert_bookmark(resource_id: int, req: BookmarkUpsertRequest):
    if req.status not in ALLOWED_BOOKMARK_STATUSES:
        raise HTTPException(status_code=400, detail="收藏状态必须是 to_read（想看）或 done（已读/已实践）")
    clean_note = req.note.strip()

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM resources WHERE id = %s", (resource_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="未找到该内容")
            cur.execute("SELECT 1 FROM users WHERE id = %s", (req.user_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="未找到该用户")

            cur.execute(
                """
                INSERT INTO user_bookmarks (user_id, resource_id, status, note)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (user_id, resource_id)
                DO UPDATE SET
                    status = EXCLUDED.status,
                    note = EXCLUDED.note,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (req.user_id, resource_id, req.status, clean_note),
            )
            summary = fetch_bookmark_summary(cur, resource_id, req.user_id)
        conn.commit()
    return summary


@router.delete("/api/resources/{resource_id}/bookmark", response_model=BookmarkSummary)
def delete_bookmark(resource_id: int, user_id: int):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM resources WHERE id = %s", (resource_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="未找到该内容")
            cur.execute(
                "DELETE FROM user_bookmarks WHERE resource_id = %s AND user_id = %s",
                (resource_id, user_id),
            )
            summary = fetch_bookmark_summary(cur, resource_id, user_id)
        conn.commit()
    return summary
