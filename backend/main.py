import html
import ipaddress
import os
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from contextlib import asynccontextmanager
from html.parser import HTMLParser
from pathlib import Path
from typing import List, Optional

import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# 加载上一级根目录中的 .env 文件
env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

DB_DSN = os.getenv("DATABASE_URL", "postgresql://admin:devpassword123@localhost:5432/knowledge_db")


def get_db_connection():
    return psycopg.connect(DB_DSN)


def ensure_schema():
    """初始化关系型表结构，并安全迁移旧的 resources.tags 字符串数组。"""
    default_categories = [
        ("生活", "生活方式、习惯养成与日常选择", 1),
        ("心理", "情绪认知、内在秩序与亲密关系", 2),
        ("工作", "职业发展、协作方法与职场实战", 3),
        ("学习", "底层学科、阅读方法与思维训练", 4),
        ("哲学与精神", "东西方哲学、宗教智慧、生死观与安身立命之学", 5),
        ("技术与工程", "编程语言、算法建模、系统架构与效率工具", 6),
        ("商业与经济", "经济规律、财富认知、组织运作与长期决策", 7),
        ("人文与社会", "历史周期、社会观察、写作表达与群体规律", 8),
    ]
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS resources (
                    id SERIAL PRIMARY KEY,
                    title VARCHAR(255) NOT NULL,
                    raw_content TEXT NOT NULL DEFAULT '',
                    summary TEXT,
                    author VARCHAR(100) DEFAULT '',
                    source_url TEXT DEFAULT '',
                    content_type VARCHAR(20) DEFAULT 'article',
                    display_mode VARCHAR(20) DEFAULT 'full_text',
                    review_status VARCHAR(20) DEFAULT 'published',
                    curation_source VARCHAR(30) DEFAULT 'manual',
                    tags TEXT[] DEFAULT '{}',
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                ALTER TABLE resources ADD COLUMN IF NOT EXISTS author VARCHAR(100) DEFAULT '';
                ALTER TABLE resources ADD COLUMN IF NOT EXISTS source_url TEXT DEFAULT '';
                ALTER TABLE resources ADD COLUMN IF NOT EXISTS content_type VARCHAR(20) DEFAULT 'article';
                ALTER TABLE resources ADD COLUMN IF NOT EXISTS display_mode VARCHAR(20) DEFAULT 'full_text';
                ALTER TABLE resources ADD COLUMN IF NOT EXISTS review_status VARCHAR(20) DEFAULT 'published';
                ALTER TABLE resources ADD COLUMN IF NOT EXISTS curation_source VARCHAR(30) DEFAULT 'manual';
                CREATE TABLE IF NOT EXISTS categories (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(50) UNIQUE NOT NULL,
                    description TEXT DEFAULT '',
                    sort_order INTEGER DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS tags (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(50) UNIQUE NOT NULL,
                    description TEXT DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS category_tags (
                    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
                    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
                    PRIMARY KEY (category_id, tag_id)
                );
                CREATE TABLE IF NOT EXISTS resource_tags (
                    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
                    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
                    PRIMARY KEY (resource_id, tag_id)
                );
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    display_name VARCHAR(50) NOT NULL DEFAULT '',
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS ratings (
                    id SERIAL PRIMARY KEY,
                    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    score INTEGER NOT NULL CHECK (score BETWEEN 1 AND 5),
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (resource_id, user_id)
                );
                CREATE TABLE IF NOT EXISTS comments (
                    id SERIAL PRIMARY KEY,
                    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # 仅在尚无用户时初始化默认读者账号
            cur.execute("SELECT COUNT(*) FROM users")
            if cur.fetchone()[0] == 0:
                cur.execute(
                    "INSERT INTO users (username, display_name) VALUES (%s, %s) ON CONFLICT (username) DO NOTHING",
                    ("default", "默认读者"),
                )

            # 仅在尚无大类时初始化默认四大类，避免覆盖用户后续自定义
            cur.execute("SELECT COUNT(*) FROM categories")
            if cur.fetchone()[0] == 0:
                cur.executemany(
                    "INSERT INTO categories (name, description, sort_order) VALUES (%s, %s, %s) ON CONFLICT (name) DO NOTHING",
                    default_categories,
                )

            # 安全迁移旧 resources.tags 数组中的标签到 tags 与 resource_tags（幂等）
            cur.execute("""
                INSERT INTO tags (name)
                SELECT DISTINCT BTRIM(t.tag)
                FROM resources r CROSS JOIN LATERAL UNNEST(r.tags) AS t(tag)
                WHERE BTRIM(t.tag) <> ''
                ON CONFLICT (name) DO NOTHING;
            """)
            cur.execute("""
                INSERT INTO resource_tags (resource_id, tag_id)
                SELECT DISTINCT r.id, tg.id
                FROM resources r
                CROSS JOIN LATERAL UNNEST(r.tags) AS t(tag)
                JOIN tags tg ON tg.name = BTRIM(t.tag)
                WHERE BTRIM(t.tag) <> ''
                ON CONFLICT DO NOTHING;
            """)
        conn.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_schema()
    yield


app = FastAPI(title="Knowledge Hub API (Standard Version)", lifespan=lifespan)

# 配置 CORS（跨域资源共享）：支持通过 CORS_ORIGINS 环境变量扩展，默认允许本地开发与容器端口
_cors_raw = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:18080")
_cors_origins = [origin.strip() for origin in _cors_raw.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
    return {"status": "ok"}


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


ALLOWED_CONTENT_TYPES = {"article", "answer", "video", "idea"}
ALLOWED_DISPLAY_MODES = {"full_text", "link_only"}
ALLOWED_REVIEW_STATUSES = {"published", "pending_review"}
ALLOWED_CURATION_SOURCES = {"manual", "workflow", "ai_draft"}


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
    tags: List[str]
    created_at: str
    rating_count: int
    avg_score: Optional[float]
    my_score: Optional[int]
    comment_count: int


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
    category_id: Optional[int] = None
    verify_url: bool = False


class RecommendItem(BaseModel):
    resource: ResourceItem
    score: float
    match_reasons: List[str]


class RecommendResponse(BaseModel):
    query: str
    recommended_tags: List[str]
    items: List[RecommendItem]


class UrlMetadataRequest(BaseModel):
    url: str


class UrlMetadataResponse(BaseModel):
    url: str
    title: str
    author: str
    summary: str
    suggested_content_type: str
    content: str
    content_valid: bool
    content_warning: str


def _format_summary(summary: Optional[str], content: str, display_mode: str) -> str:
    if summary and summary.strip():
        return summary.strip()
    clean = content.strip()
    if clean:
        return clean[:100] + ("..." if len(clean) > 100 else "")
    return "暂无内容介绍，请点击原文链接查看。" if display_mode == "link_only" else ""


@app.get("/api/categories", response_model=List[CategoryItem])
def list_categories():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    c.id,
                    c.name,
                    COALESCE(c.description, ''),
                    c.sort_order,
                    COUNT(DISTINCT ct.tag_id) AS tag_count,
                    COUNT(DISTINCT r_pub.id) AS resource_count
                FROM categories c
                LEFT JOIN category_tags ct ON ct.category_id = c.id
                LEFT JOIN resource_tags rt ON rt.tag_id = ct.tag_id
                LEFT JOIN resources r_pub
                    ON r_pub.id = rt.resource_id
                   AND COALESCE(r_pub.review_status, 'published') = 'published'
                GROUP BY c.id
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


@app.post("/api/categories", response_model=CategoryItem)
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


@app.get("/api/tags", response_model=List[TagItem])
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
                ORDER BY resource_count DESC, t.name ASC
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


@app.post("/api/tags", response_model=TagItem)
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

    for item in list_tags():
        if item.id == tag_id:
            return item
    raise HTTPException(status_code=404, detail="未找到该标签")


@app.put("/api/tags/{tag_id}/categories", response_model=TagItem)
def assign_tag_categories(tag_id: int, req: TagCategoryAssignRequest):
    unique_cat_ids = list(dict.fromkeys(req.category_ids))
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, COALESCE(description, '') FROM tags WHERE id = %s", (tag_id,))
            tag_row = cur.fetchone()
            if not tag_row:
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

    # 查询并返回更新后的标签信息
    for item in list_tags():
        if item.id == tag_id:
            return item
    raise HTTPException(status_code=404, detail="未找到该标签")


@app.put("/api/tags/{tag_id}", response_model=TagItem)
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

    for item in list_tags():
        if item.id == tag_id:
            return item
    raise HTTPException(status_code=404, detail="未找到该标签")


@app.get("/api/users", response_model=List[UserItem])
def list_users():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, username, display_name FROM users ORDER BY id ASC")
            return [UserItem(id=r[0], username=r[1], display_name=r[2] or r[1]) for r in cur.fetchall()]


@app.post("/api/users", response_model=UserItem)
def create_or_get_user(req: UserCreateRequest):
    clean_name = req.username.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="用户名不能为空")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, display_name FROM users WHERE username = %s OR display_name = %s",
                (clean_name, clean_name),
            )
            existing = cur.fetchone()
            if existing:
                return UserItem(id=existing[0], username=existing[1], display_name=existing[2] or existing[1])

            cur.execute(
                "INSERT INTO users (username, display_name) VALUES (%s, %s) RETURNING id, username, display_name",
                (clean_name, clean_name),
            )
            row = cur.fetchone()
        conn.commit()
    return UserItem(id=row[0], username=row[1], display_name=row[2] or row[1])


@app.get("/api/resources/pending-count")
def get_pending_count():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM resources WHERE review_status = 'pending_review'")
            return {"pending_count": cur.fetchone()[0]}


@app.get("/api/resources", response_model=List[ResourceItem])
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
        _verify_url_accessible(clean_source_url, require_body=(display_mode == "full_text"))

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


@app.post("/api/resources", response_model=ResourceItem)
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


@app.put("/api/resources/{resource_id}", response_model=ResourceItem)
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
            rating_summary = _fetch_rating_summary(cur, resource_id, user_id)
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


@app.post("/api/resources/{resource_id}/approve", response_model=ResourceItem)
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
                _verify_url_accessible(source_url, require_body=(display_mode == "full_text"))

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
            rating_summary = _fetch_rating_summary(cur, resource_id, user_id)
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


_DILEMMA_STOP_PATTERN = re.compile(r"(如何|怎么|怎样|怎么办|为什么|什么|哪些|总是|经常|感觉|非常|还是|可以|应该|的|了|吗|呢|啊|呀|把|被|在|和|与|我|你|他|是|有)")
_DILEMMA_SYNONYMS = {
    "打断": ["时间表", "专注", "注意力"],
    "会议": ["时间表", "管理者", "专注"],
    "吵架": ["沟通", "四骑士", "亲密关系"],
    "冷战": ["沟通", "筑墙", "四骑士"],
    "伴侣": ["亲密关系", "伴侣", "沟通"],
    "睡不好": ["睡眠", "节律"],
    "熬夜": ["睡眠", "精力"],
    "精力": ["精力", "睡眠"],
    "理财": ["金钱", "财富", "投资"],
    "投资": ["金钱", "财富", "投资", "复利"],
    "看书": ["阅读", "记忆", "笔记"],
    "忘": ["记忆", "间隔重复", "笔记"],
    "记忆": ["记忆", "间隔重复"],
    "线代": ["线性代数", "矩阵", "向量"],
    "矩阵": ["线性代数", "矩阵"],
    "微积分": ["微积分", "数学分析", "导数"],
    "导数": ["微积分", "数学分析"],
    "职场": ["职业", "工作"],
    "毕业": ["职业", "专业"],
    "短视频": ["数字极简", "手机", "注意力"],
    "戒断": ["数字极简", "注意力"],
    "手机": ["数字极简", "专注"],
    "贝叶斯": ["贝叶斯", "概率"],
    "拖延": ["拖延", "两分钟", "行动"],
    "阳明": ["阳明", "传习录", "知行合一"],
    "佛学": ["佛学", "佛教", "金刚经"],
    "执念": ["佛学", "执念", "金刚经"],
}


def _tokenize_dilemma(query: str) -> tuple[List[str], List[str]]:
    clean = query.strip().lower()
    if not clean:
        return [], []

    direct_tokens: List[str] = []
    # 提取英文词（如 python）
    for eng in re.findall(r"[a-z0-9]{2,}", clean):
        direct_tokens.append(eng)

    # 切分中文短语并生成 2-gram / 3-gram 词块
    stripped = _DILEMMA_STOP_PATTERN.sub(" ", clean)
    for span in re.findall(r"[\u4e00-\u9fff]{2,}", stripped):
        if len(span) <= 4:
            direct_tokens.append(span)
        for n in (2, 3):
            if len(span) >= n:
                for i in range(len(span) - n + 1):
                    direct_tokens.append(span[i : i + n])

    direct_tokens = list(dict.fromkeys(direct_tokens))
    expanded_tokens: List[str] = []
    for key, syns in _DILEMMA_SYNONYMS.items():
        if key in clean:
            expanded_tokens.extend(syns)
    expanded_tokens = [t for t in dict.fromkeys(expanded_tokens) if t not in direct_tokens]
    return direct_tokens, expanded_tokens


@app.get("/api/recommend", response_model=RecommendResponse)
def recommend_for_dilemma(q: str, user_id: Optional[int] = None, limit: int = 5):
    clean_q = q.strip()
    if not clean_q:
        raise HTTPException(status_code=400, detail="请输入你想解决的困惑或问题")

    direct_tokens, expanded_tokens = _tokenize_dilemma(clean_q)
    all_tokens = direct_tokens + expanded_tokens
    if not all_tokens:
        return RecommendResponse(query=clean_q, recommended_tags=[], items=[])

    resources = list_resources(user_id=user_id, status="published", limit=500, offset=0)
    tags_meta = {t.name: t.description for t in list_tags()}

    scored_items: List[RecommendItem] = []
    tag_scores: dict[str, float] = {}

    for item in resources:
        score = 0.0
        reasons: List[str] = []
        tags_lower = [(t, t.lower(), tags_meta.get(t, "").lower()) for t in item.tags]
        title_l = item.title.lower()
        summary_l = item.summary.lower()
        content_l = item.content.lower()

        matched_tokens = set()
        for tok in all_tokens:
            weight_scale = 1.0 if tok in direct_tokens else 0.75
            hit_here = False
            for tag_orig, tag_l, tag_desc_l in tags_lower:
                if tok in tag_l:
                    score += 6.0 * weight_scale
                    tag_scores[tag_orig] = tag_scores.get(tag_orig, 0.0) + 6.0 * weight_scale
                    matched_tokens.add(f"#{tag_orig}")
                    hit_here = True
                elif tag_desc_l and tok in tag_desc_l:
                    score += 2.5 * weight_scale
                    tag_scores[tag_orig] = tag_scores.get(tag_orig, 0.0) + 2.5 * weight_scale
                    hit_here = True
            if tok in title_l:
                score += 4.0 * weight_scale
                matched_tokens.add(tok)
                hit_here = True
            if tok in summary_l:
                score += 2.5 * weight_scale
                matched_tokens.add(tok)
                hit_here = True
            if tok in content_l:
                score += 1.2 * weight_scale
                if not hit_here:
                    matched_tokens.add(tok)

        if score > 0:
            if item.avg_score:
                score += 0.15 * item.avg_score
            reasons = [f"匹配：{', '.join(sorted(matched_tokens)[:5])}"]
            scored_items.append(
                RecommendItem(resource=item, score=round(score, 2), match_reasons=reasons)
            )

    scored_items.sort(
        key=lambda x: (x.score, x.resource.avg_score or 0.0, x.resource.rating_count),
        reverse=True,
    )
    recommended_tags = [
        name for name, _ in sorted(tag_scores.items(), key=lambda kv: kv[1], reverse=True)[:3]
    ]
    safe_limit = max(1, min(limit, 20))
    return RecommendResponse(
        query=clean_q,
        recommended_tags=recommended_tags,
        items=scored_items[:safe_limit],
    )


def _fetch_rating_summary(cur, resource_id: int, user_id: Optional[int]) -> RatingSummary:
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


@app.put("/api/resources/{resource_id}/rating", response_model=RatingSummary)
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
            summary = _fetch_rating_summary(cur, resource_id, req.user_id)
        conn.commit()
    return summary


@app.delete("/api/resources/{resource_id}/rating", response_model=RatingSummary)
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
            summary = _fetch_rating_summary(cur, resource_id, user_id)
        conn.commit()
    return summary


@app.get("/api/resources/{resource_id}/comments", response_model=List[CommentItem])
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


@app.post("/api/resources/{resource_id}/comments", response_model=CommentItem)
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


@app.delete("/api/comments/{comment_id}")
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


@app.delete("/api/resources/{resource_id}")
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


class _HeadMetaParser(HTMLParser):
    """提取网页 <title>、OpenGraph/meta 标签与可读 Markdown 正文。"""

    _SKIP_TAGS = {"script", "style", "nav", "header", "footer", "aside", "noscript", "svg", "form", "button"}
    _BLOCK_TAGS = {"p", "div", "section", "article", "main", "tr", "hr"}
    _HEADING_LEVELS = {"h1": "#", "h2": "##", "h3": "###", "h4": "####"}

    def __init__(self):
        super().__init__()
        self._in_title = False
        self._in_head = False
        self._title_parts: List[str] = []
        self.meta: dict[str, str] = {}

        self._skip_depth = 0
        self._in_body = False
        self._in_main_depth = 0
        self._in_pre = False
        self._in_blockquote = False
        self._heading_prefix: Optional[str] = None
        self._main_chunks: List[str] = []
        self._body_chunks: List[str] = []

    def _append(self, text: str):
        if self._in_main_depth > 0:
            self._main_chunks.append(text)
        elif self._in_body or not self._in_head:
            self._body_chunks.append(text)

    def handle_starttag(self, tag: str, attrs):
        tag_lower = tag.lower()
        if tag_lower == "head":
            self._in_head = True
        elif tag_lower == "title":
            self._in_title = True
        elif tag_lower == "meta":
            attr_map = {k.lower(): (v or "").strip() for k, v in attrs}
            key = (attr_map.get("property") or attr_map.get("name") or "").lower()
            content = attr_map.get("content", "")
            if key and content and key not in self.meta:
                self.meta[key] = content

        if tag_lower in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0 or (self._in_head and tag_lower != "body"):
            return

        if tag_lower == "body":
            self._in_head = False
            self._in_body = True
        elif tag_lower in ("article", "main"):
            self._in_main_depth += 1
            self._append("\n\n")
        elif tag_lower in self._HEADING_LEVELS:
            self._heading_prefix = self._HEADING_LEVELS[tag_lower]
            self._append(f"\n\n{self._heading_prefix} ")
        elif tag_lower == "li":
            self._append("\n- ")
        elif tag_lower == "blockquote":
            self._in_blockquote = True
            self._append("\n\n> ")
        elif tag_lower == "pre":
            self._in_pre = True
            self._append("\n\n```\n")
        elif tag_lower == "code" and not self._in_pre:
            self._append("`")
        elif tag_lower == "br":
            self._append("\n")
        elif tag_lower in self._BLOCK_TAGS:
            self._append("\n\n")

    def handle_endtag(self, tag: str):
        tag_lower = tag.lower()
        if tag_lower == "head":
            self._in_head = False
        elif tag_lower == "title":
            self._in_title = False
        if tag_lower in self._SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth > 0 or self._in_head:
            return

        if tag_lower == "body":
            self._in_body = False
        elif tag_lower in ("article", "main"):
            self._in_main_depth = max(0, self._in_main_depth - 1)
            self._append("\n\n")
        elif tag_lower in self._HEADING_LEVELS:
            self._heading_prefix = None
            self._append("\n\n")
        elif tag_lower == "blockquote":
            self._in_blockquote = False
            self._append("\n\n")
        elif tag_lower == "pre":
            self._in_pre = False
            self._append("\n```\n\n")
        elif tag_lower == "code" and not self._in_pre:
            self._append("`")
        elif tag_lower in self._BLOCK_TAGS:
            self._append("\n\n")

    def handle_data(self, data: str):
        if self._in_title:
            self._title_parts.append(data)
        if self._skip_depth > 0 or self._in_head:
            return
        if self._in_pre:
            self._append(html.unescape(data))
            return
        cleaned = re.sub(r"[ \t\r\n]+", " ", html.unescape(data))
        if cleaned.strip():
            self._append(cleaned)

    @property
    def page_title(self) -> str:
        return "".join(self._title_parts)

    @property
    def markdown_content(self) -> str:
        raw = "".join(self._main_chunks) if len("".join(self._main_chunks).strip()) >= 150 else "".join(self._body_chunks)
        lines = [line.strip() for line in raw.splitlines()]
        normalized = "\n".join(lines)
        normalized = re.sub(r"\n{3,}", "\n\n", normalized).strip()
        if len(normalized) > 50000:
            normalized = normalized[:50000].rstrip() + "\n\n..."
        return normalized


_BAD_SHELL_MARKERS = (
    "enable javascript",
    "please enable cookies",
    "just a moment...",
    "access denied",
    "403 forbidden",
    "404 not found",
    "checking your browser",
)


def _validate_extracted_body(markdown_text: str) -> tuple[bool, str]:
    compact = re.sub(r"\s+", "", markdown_text)
    if len(compact) < 120:
        return False, "网页未提取到足够的正文内容（可能是动态渲染页或视频页），建议选择“仅展示外链”或手动粘贴正文"
    lowered = markdown_text.lower()
    if any(marker in lowered for marker in _BAD_SHELL_MARKERS) and len(compact) < 600:
        return False, "网页返回了反爬校验或错误提示壳页面，未保存该正文"
    return True, "已提取并校验网页正文排版，可直接站内阅读"


def _verify_url_accessible(raw_url: str, require_body: bool = False):
    _validate_public_url(raw_url)
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    request = urllib.request.Request(
        raw_url.strip(),
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        },
    )
    try:
        with opener.open(request, timeout=8) as resp:
            _validate_public_url(resp.geturl())
            if resp.status >= 400:
                raise HTTPException(status_code=400, detail=f"链接校验失败（HTTP {resp.status}），未放入数据库")
            if require_body:
                ct = resp.headers.get("Content-Type", "").lower()
                if "html" in ct or "xml" in ct:
                    html_text = _decode_html_bytes(resp.read(512 * 1024), resp.headers.get_content_charset())
                    parser = _HeadMetaParser()
                    parser.feed(html_text)
                    parser.close()
                    ok, reason = _validate_extracted_body(parser.markdown_content)
                    if not ok:
                        raise HTTPException(status_code=400, detail=f"网页内容校验未通过：{reason}")
    except HTTPException:
        raise
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 410):
            raise HTTPException(status_code=400, detail=f"原文链接已失效（HTTP {exc.code}），未放入数据库")
        raise HTTPException(status_code=400, detail=f"链接校验失败（HTTP {exc.code}），请先确认链接可正常打开")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise HTTPException(status_code=400, detail="原文链接无法连接或超时，未放入数据库")


_BLOCKED_NETWORKS = (
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
)


def _validate_public_url(raw_url: str) -> urllib.parse.ParseResult:
    parsed = urllib.parse.urlparse(raw_url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(status_code=400, detail="请输入有效的 http:// 或 https:// 链接")

    hostname = parsed.hostname.lower()
    if hostname == "localhost" or hostname.endswith(".local"):
        raise HTTPException(status_code=400, detail="不允许读取内网或本地地址")

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        raise HTTPException(status_code=400, detail="无法解析该链接的域名，请检查网址是否正确")

    for info in addr_infos:
        ip_str = info[4][0].split("%")[0]
        ip_obj = ipaddress.ip_address(ip_str)
        if (
            ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_unspecified
            or any(ip_obj in net for net in _BLOCKED_NETWORKS)
        ):
            raise HTTPException(status_code=400, detail="不允许读取内网或本地地址")
    return parsed


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(value or "")).strip()


def _decode_html_bytes(raw_bytes: bytes, header_charset: Optional[str]) -> str:
    candidates = []
    if header_charset:
        candidates.append(header_charset)
    sniff_match = re.search(rb'charset=["\']?\s*([a-zA-Z0-9_-]+)', raw_bytes[:2048], re.IGNORECASE)
    if sniff_match:
        candidates.append(sniff_match.group(1).decode("ascii", errors="ignore"))
    candidates.extend(["utf-8", "gb18030", "latin-1"])

    for enc in candidates:
        try:
            return raw_bytes.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def _suggest_content_type(parsed: urllib.parse.ParseResult, og_type: str) -> str:
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()
    if og_type.lower().startswith("video") or any(
        domain in host for domain in ("bilibili.com", "youtube.com", "youtu.be", "vimeo.com")
    ):
        return "video"
    if "zhihu.com" in host and ("/question/" in path or "/answer/" in path):
        return "answer"
    return "article"


@app.post("/api/metadata/fetch", response_model=UrlMetadataResponse)
def fetch_url_metadata(req: UrlMetadataRequest):
    clean_url = req.url.strip()
    parsed = _validate_public_url(clean_url)

    opener = urllib.request.build_opener(_SafeRedirectHandler())
    request = urllib.request.Request(
        clean_url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        },
    )

    try:
        with opener.open(request, timeout=8) as resp:
            final_url = resp.geturl()
            final_parsed = _validate_public_url(final_url)
            content_type_header = resp.headers.get("Content-Type", "")
            if "html" not in content_type_header.lower() and "xml" not in content_type_header.lower():
                raise HTTPException(status_code=400, detail="该链接不是常规网页（如 PDF/图片/文件），请手动填写标题与介绍")
            raw_bytes = resp.read(1536 * 1024)
            html_text = _decode_html_bytes(raw_bytes, resp.headers.get_content_charset())
    except HTTPException:
        raise
    except urllib.error.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"目标网站返回 HTTP {exc.code}（可能限制自动读取），请手动填写标题与介绍",
        )
    except (urllib.error.URLError, TimeoutError, OSError):
        raise HTTPException(status_code=502, detail="读取网页超时或连接失败，请手动填写标题与介绍")

    parser = _HeadMetaParser()
    parser.feed(html_text)
    parser.close()

    title = _clean_text(
        parser.meta.get("og:title")
        or parser.meta.get("twitter:title")
        or parser.page_title
    )
    author = _clean_text(
        parser.meta.get("author")
        or parser.meta.get("article:author")
        or parser.meta.get("og:site_name")
        or (final_parsed.hostname or "")
    )
    summary = _clean_text(
        parser.meta.get("og:description")
        or parser.meta.get("description")
        or parser.meta.get("twitter:description")
    )
    suggested_type = _suggest_content_type(final_parsed, parser.meta.get("og:type", ""))
    extracted_md = parser.markdown_content
    content_valid, content_warning = _validate_extracted_body(extracted_md)

    return UrlMetadataResponse(
        url=final_url,
        title=title,
        author=author,
        summary=summary,
        suggested_content_type=suggested_type,
        content=extracted_md if content_valid else "",
        content_valid=content_valid,
        content_warning=content_warning,
    )
