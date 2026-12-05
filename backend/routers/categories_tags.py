from typing import List, Optional

from fastapi import APIRouter, HTTPException

from db import get_db_connection
from schemas import (
    CategoryCreateRequest,
    CategoryItem,
    TagCategoryAssignRequest,
    TagCreateRequest,
    TagItem,
    TagUpdateRequest,
)

router = APIRouter()


@router.get("/api/categories", response_model=List[CategoryItem])
def list_categories():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    c.id,
                    c.name,
                    COALESCE(c.description, ''),
                    c.sort_order,
                    (
                        SELECT COUNT(DISTINCT ct.tag_id)
                        FROM category_tags ct
                        JOIN tags t_ct ON t_ct.id = ct.tag_id
                        WHERE ct.category_id = c.id
                          AND COALESCE(t_ct.description, '') NOT LIKE '【元标签】%'
                    ) AS tag_count,
                    (
                        SELECT COUNT(DISTINCT r_pub.id)
                        FROM resources r_pub
                        WHERE COALESCE(r_pub.review_status, 'published') = 'published'
                          AND (
                              r_pub.primary_category_id = c.id
                              OR (
                                  r_pub.primary_category_id IS NULL
                                  AND EXISTS (
                                      SELECT 1
                                      FROM resource_tags rt
                                      JOIN category_tags ct ON ct.tag_id = rt.tag_id
                                      WHERE rt.resource_id = r_pub.id
                                        AND ct.category_id = c.id
                                  )
                              )
                          )
                    ) AS resource_count
                FROM categories c
                ORDER BY c.sort_order ASC, c.id ASC
            """)
            return [
                CategoryItem(
                    id=row[0],
                    name=row[1],
                    description=row[2],
                    sort_order=row[3],
                    tag_count=row[4],
                    resource_count=row[5],
                )
                for row in cur.fetchall()
            ]


@router.post("/api/categories", response_model=CategoryItem)
def create_category(req: CategoryCreateRequest):
    name = req.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="大类名称不能为空")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM categories WHERE name = %s", (name,))
            if cur.fetchone():
                raise HTTPException(status_code=400, detail="该大类已存在")

            cur.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM categories")
            next_order = cur.fetchone()[0]
            cur.execute(
                """INSERT INTO categories (name, description, sort_order)
                   VALUES (%s, %s, %s)
                   RETURNING id, name, description, sort_order""",
                (name, (req.description or "").strip(), next_order),
            )
            row = cur.fetchone()
        conn.commit()

    return CategoryItem(
        id=row[0],
        name=row[1],
        description=row[2] or "",
        sort_order=row[3],
        tag_count=0,
        resource_count=0,
    )


@router.get("/api/tags", response_model=List[TagItem])
def list_tags(category_id: Optional[int] = None):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    t.id,
                    t.name,
                    COALESCE(t.description, ''),
                    COUNT(DISTINCT r_pub.id) AS resource_count,
                    COALESCE(
                        ARRAY_AGG(DISTINCT c.id ORDER BY c.id) FILTER (WHERE c.id IS NOT NULL),
                        '{}'::integer[]
                    ) AS category_ids,
                    COALESCE(
                        ARRAY_AGG(DISTINCT c.name ORDER BY c.name) FILTER (WHERE c.name IS NOT NULL),
                        '{}'::text[]
                    ) AS category_names
                FROM tags t
                LEFT JOIN resource_tags rt ON rt.tag_id = t.id
                LEFT JOIN resources r_pub
                    ON r_pub.id = rt.resource_id
                   AND COALESCE(r_pub.review_status, 'published') = 'published'
                LEFT JOIN category_tags ct ON ct.tag_id = t.id
                LEFT JOIN categories c ON c.id = ct.category_id
                WHERE (%s::integer IS NULL OR EXISTS (
                    SELECT 1 FROM category_tags ct_filter
                    WHERE ct_filter.tag_id = t.id AND ct_filter.category_id = %s
                ))
                GROUP BY t.id
                ORDER BY
                    CASE WHEN COALESCE(t.description, '') LIKE '【元标签】%%' THEN 1 ELSE 0 END ASC,
                    resource_count DESC,
                    t.name ASC
                """,
                (category_id, category_id),
            )
            return [
                TagItem(
                    id=row[0],
                    name=row[1],
                    description=row[2],
                    resource_count=row[3],
                    category_ids=list(row[4] or []),
                    category_names=list(row[5] or []),
                )
                for row in cur.fetchall()
            ]


def _get_tag_by_id(tag_id: int) -> TagItem:
    for item in list_tags():
        if item.id == tag_id:
            return item
    raise HTTPException(status_code=404, detail="未找到该标签")


@router.post("/api/tags", response_model=TagItem)
def create_tag(req: TagCreateRequest):
    clean_name = req.name.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="标签名称不能为空")
    unique_cat_ids = list(dict.fromkeys(req.category_ids))

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM tags WHERE name = %s", (clean_name,))
            if cur.fetchone():
                raise HTTPException(status_code=400, detail="该标签已存在")

            if unique_cat_ids:
                cur.execute("SELECT id FROM categories WHERE id = ANY(%s)", (unique_cat_ids,))
                found_ids = {r[0] for r in cur.fetchall()}
                if len(found_ids) != len(unique_cat_ids):
                    raise HTTPException(status_code=400, detail="包含不存在的大类 ID")

            cur.execute(
                "INSERT INTO tags (name, description) VALUES (%s, %s) RETURNING id",
                (clean_name, (req.description or "").strip()),
            )
            tag_id = cur.fetchone()[0]
            if unique_cat_ids:
                cur.executemany(
                    "INSERT INTO category_tags (category_id, tag_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    [(cid, tag_id) for cid in unique_cat_ids],
                )
        conn.commit()

    return _get_tag_by_id(tag_id)


@router.put("/api/tags/{tag_id}/categories", response_model=TagItem)
def assign_tag_categories(tag_id: int, req: TagCategoryAssignRequest):
    unique_cat_ids = list(dict.fromkeys(req.category_ids))
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM tags WHERE id = %s", (tag_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="未找到该标签")

            if unique_cat_ids:
                cur.execute("SELECT id FROM categories WHERE id = ANY(%s)", (unique_cat_ids,))
                found_ids = {r[0] for r in cur.fetchall()}
                if len(found_ids) != len(unique_cat_ids):
                    raise HTTPException(status_code=400, detail="包含不存在的大类 ID")

            cur.execute("DELETE FROM category_tags WHERE tag_id = %s", (tag_id,))
            if unique_cat_ids:
                cur.executemany(
                    "INSERT INTO category_tags (category_id, tag_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    [(cid, tag_id) for cid in unique_cat_ids],
                )
        conn.commit()

    return _get_tag_by_id(tag_id)


@router.put("/api/tags/{tag_id}", response_model=TagItem)
def update_tag_description(tag_id: int, req: TagUpdateRequest):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE tags SET description = %s WHERE id = %s RETURNING id",
                (req.description.strip(), tag_id),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="未找到该标签")
        conn.commit()

    return _get_tag_by_id(tag_id)
