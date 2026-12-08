from typing import List

from fastapi import APIRouter, HTTPException

from db import get_db_connection
from schemas import (
    FeedSyncRequest,
    FeedSyncResponse,
    RssSourceCreateRequest,
    RssSourceItem,
)
from services.feed_ingestor import sync_single_feed
from services.url_fetcher import _validate_public_url

router = APIRouter()

DEFAULT_CURATED_FEEDS = [
    ("Farnam Street (思维模型与决策)", "https://fs.blog/feed/", "思维与认知", ["底层思维模型", "决策科学与行为偏差"]),
    ("Paul Graham Essays (创业、写作与思考)", "http://www.aaronsw.com/2002/feeds/pgessays.rss", "思维与认知", ["信息处理与学习科学"]),
    ("Collaborative Fund (Morgan Housel 金钱与行为)", "https://collabfund.com/blog/feed/", "财富与价值", ["金融市场与资产配置", "决策科学与行为偏差"]),
    ("Our World in Data (长周期全球数据洞察)", "https://ourworldindata.org/atom.xml", "文明与社会", ["历史周期与大势", "地球生态与自然环境"]),
    ("Aeon Magazine (哲学、科学与人文深度长文)", "https://aeon.co/feed.rss", "精神与大道", ["中西哲学与思辨"]),
]


def _row_to_rss_item(r) -> RssSourceItem:
    return RssSourceItem(
        id=r[0],
        name=r[1],
        feed_url=r[2],
        default_primary_category_id=r[3],
        default_primary_category_name=r[4],
        default_tags=list(r[5] or []),
        enabled=bool(r[6]),
        last_fetched_at=r[7].strftime("%Y-%m-%d %H:%M") if r[7] else None,
        last_status=r[8] or "",
    )


@router.get("/api/feeds", response_model=List[RssSourceItem])
def list_feeds():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    f.id,
                    f.name,
                    f.feed_url,
                    f.default_primary_category_id,
                    COALESCE(c.name, ''),
                    COALESCE(f.default_tags, '{}'::text[]),
                    f.enabled,
                    f.last_fetched_at,
                    COALESCE(f.last_status, '')
                FROM rss_sources f
                LEFT JOIN categories c ON c.id = f.default_primary_category_id
                ORDER BY f.id ASC
                """
            )
            return [_row_to_rss_item(r) for r in cur.fetchall()]


@router.post("/api/feeds", response_model=RssSourceItem)
def create_feed(req: RssSourceCreateRequest):
    clean_name = req.name.strip()
    clean_url = req.feed_url.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="订阅源名称不能为空")
    _validate_public_url(clean_url)
    clean_tags = list(dict.fromkeys(t.strip() for t in req.default_tags if t.strip()))

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM rss_sources WHERE feed_url = %s", (clean_url,))
            if cur.fetchone():
                raise HTTPException(status_code=400, detail="该订阅源链接已存在")
            if req.default_primary_category_id is not None:
                cur.execute("SELECT 1 FROM categories WHERE id = %s", (req.default_primary_category_id,))
                if not cur.fetchone():
                    raise HTTPException(status_code=400, detail="所选默认主域不存在")
            cur.execute(
                """
                INSERT INTO rss_sources (name, feed_url, default_primary_category_id, default_tags)
                VALUES (%s, %s, %s, %s)
                RETURNING id
                """,
                (clean_name, clean_url, req.default_primary_category_id, clean_tags),
            )
            fid = cur.fetchone()[0]
        conn.commit()

    return next(item for item in list_feeds() if item.id == fid)


@router.post("/api/feeds/seed-defaults", response_model=List[RssSourceItem])
def seed_default_feeds():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT name, id FROM categories")
            cat_by_name = {name: cid for name, cid in cur.fetchall()}
            for name, url, cat_name, tags in DEFAULT_CURATED_FEEDS:
                cur.execute(
                    """
                    INSERT INTO rss_sources (name, feed_url, default_primary_category_id, default_tags)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (feed_url) DO NOTHING
                    """,
                    (name, url, cat_by_name.get(cat_name), tags),
                )
        conn.commit()
    return list_feeds()


@router.delete("/api/feeds/{feed_id}")
def delete_feed(feed_id: int):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM rss_sources WHERE id = %s RETURNING id", (feed_id,))
            deleted = cur.fetchone()
        conn.commit()
    if not deleted:
        raise HTTPException(status_code=404, detail="未找到该订阅源")
    return {"message": "已删除订阅源", "id": feed_id}


@router.post("/api/feeds/{feed_id}/sync", response_model=FeedSyncResponse)
def sync_feed(feed_id: int, req: FeedSyncRequest = FeedSyncRequest()):
    return sync_single_feed(feed_id, limit=req.limit, ai_enrich=req.ai_enrich)


@router.post("/api/feeds/sync-all", response_model=List[FeedSyncResponse])
def sync_all_feeds(req: FeedSyncRequest = FeedSyncRequest()):
    feeds = [f for f in list_feeds() if f.enabled]
    results: List[FeedSyncResponse] = []
    for f in feeds:
        try:
            results.append(sync_single_feed(f.id, limit=req.limit, ai_enrich=req.ai_enrich))
        except HTTPException as exc:
            results.append(
                FeedSyncResponse(
                    feed_id=f.id,
                    feed_name=f.name,
                    fetched=0,
                    inserted_pending=0,
                    skipped_duplicate=0,
                    failed=1,
                    entries=[],
                )
            )
            _ = exc
    return results
