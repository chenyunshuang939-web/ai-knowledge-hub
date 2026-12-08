import html
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Dict, List, Optional

from fastapi import HTTPException

from db import get_db_connection
from routers.categories_tags import list_categories, list_tags
from schemas import FeedSyncEntryResult, FeedSyncResponse
from services.url_fetcher import (
    _SafeRedirectHandler,
    _decode_html_bytes,
    _validate_public_url,
    extract_url_metadata,
)


@dataclass
class FeedEntry:
    title: str
    url: str
    author: str = ""
    summary: str = ""


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1].lower() if "}" in tag else tag.lower()


def _clean_snippet(raw: str, limit: int = 300) -> str:
    no_tags = re.sub(r"<[^>]+>", " ", html.unescape(raw or ""))
    compact = re.sub(r"\s+", " ", no_tags).strip()
    return compact[:limit] + ("..." if len(compact) > limit else "")


def parse_feed_xml(xml_text: str, limit: int = 10) -> List[FeedEntry]:
    """兼容解析 RSS 2.0 (<item>) 与 Atom (<entry>) 订阅源 XML。"""
    clean_xml = (xml_text or "").lstrip("\ufeff").strip()
    if not clean_xml:
        return []
    try:
        root = ET.fromstring(clean_xml)
    except ET.ParseError as exc:
        raise HTTPException(status_code=502, detail=f"订阅源 XML 解析失败：{exc}")

    entries: List[FeedEntry] = []
    root_name = _strip_ns(root.tag)

    if root_name == "feed":
        # Atom 1.0
        for child in root:
            if _strip_ns(child.tag) != "entry":
                continue
            title = ""
            url = ""
            author = ""
            summary = ""
            for elem in child:
                ename = _strip_ns(elem.tag)
                if ename == "title" and not title:
                    title = _clean_snippet("".join(elem.itertext()), 200)
                elif ename == "link":
                    href = (elem.attrib.get("href") or "").strip()
                    rel = (elem.attrib.get("rel") or "alternate").lower()
                    if href and (not url or rel == "alternate"):
                        url = href
                elif ename == "author" and not author:
                    for sub in elem:
                        if _strip_ns(sub.tag) == "name":
                            author = _clean_snippet("".join(sub.itertext()), 80)
                elif ename in ("summary", "content") and not summary:
                    summary = _clean_snippet("".join(elem.itertext()), 300)
            if url:
                entries.append(FeedEntry(title=title, url=url, author=author, summary=summary))
            if len(entries) >= limit:
                break
    else:
        # RSS 2.0 / RDF
        for item in root.iter():
            if _strip_ns(item.tag) != "item":
                continue
            title = ""
            url = ""
            author = ""
            summary = ""
            for elem in item:
                ename = _strip_ns(elem.tag)
                text_val = "".join(elem.itertext()).strip()
                if ename == "title" and not title:
                    title = _clean_snippet(text_val, 200)
                elif ename == "link" and not url and text_val.startswith(("http://", "https://")):
                    url = text_val
                elif ename == "guid" and not url and text_val.startswith(("http://", "https://")):
                    url = text_val
                elif ename in ("creator", "author") and not author:
                    author = _clean_snippet(text_val, 80)
                elif ename in ("description", "encoded") and not summary:
                    summary = _clean_snippet(text_val, 300)
            if url:
                entries.append(FeedEntry(title=title, url=url, author=author, summary=summary))
            if len(entries) >= limit:
                break

    return entries


def fetch_feed_entries(feed_url: str, limit: int = 5) -> List[FeedEntry]:
    clean_url = feed_url.strip()
    _validate_public_url(clean_url)
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    req = urllib.request.Request(
        clean_url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9,*/*;q=0.8",
        },
    )
    try:
        with opener.open(req, timeout=15) as resp:
            _validate_public_url(resp.geturl())
            if resp.status >= 400:
                raise HTTPException(status_code=502, detail=f"订阅源返回 HTTP {resp.status}")
            raw_bytes = resp.read(2048 * 1024)
            xml_text = _decode_html_bytes(raw_bytes, resp.headers.get_content_charset())
    except HTTPException:
        raise
    except urllib.error.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"订阅源访问失败（HTTP {exc.code}）")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HTTPException(status_code=502, detail=f"订阅源连接超时或不可达：{exc}")

    return parse_feed_xml(xml_text, limit=limit)


def sync_single_feed(
    feed_id: int,
    *,
    limit: int = 3,
    ai_enrich: bool = True,
) -> FeedSyncResponse:
    safe_limit = max(1, min(limit, 10))
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, feed_url, default_primary_category_id, COALESCE(default_tags, '{}'::text[])
                FROM rss_sources
                WHERE id = %s
                """,
                (feed_id,),
            )
            feed_row = cur.fetchone()
            if not feed_row:
                raise HTTPException(status_code=404, detail="未找到该订阅源")

    fid, feed_name, feed_url, default_cat_id, default_tags = feed_row
    default_tags_list = list(default_tags or [])

    try:
        entries = fetch_feed_entries(feed_url, limit=safe_limit)
    except HTTPException as exc:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE rss_sources SET last_fetched_at = CURRENT_TIMESTAMP, last_status = %s WHERE id = %s",
                    (f"拉取失败：{exc.detail}"[:250], fid),
                )
            conn.commit()
        raise

    categories_ctx = [
        {"id": c.id, "name": c.name, "description": c.description}
        for c in list_categories()
    ]
    tags_ctx = [
        {"id": t.id, "name": t.name, "description": t.description, "category_names": t.category_names}
        for t in list_tags()
    ]
    valid_tag_ids_by_name: Dict[str, int] = {t["name"]: t["id"] for t in tags_ctx}

    results: List[FeedSyncEntryResult] = []
    inserted = 0
    skipped = 0
    failed = 0

    for entry in entries:
        entry_url = entry.url.strip()
        entry_title = entry.title.strip()

        # 严格按 source_url 与 title 去重（覆盖 published 与 pending_review）
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id FROM resources WHERE source_url = %s OR (title = %s AND %s <> '') LIMIT 1",
                    (entry_url, entry_title, entry_title),
                )
                if cur.fetchone():
                    skipped += 1
                    results.append(
                        FeedSyncEntryResult(
                            title=entry_title or entry_url,
                            url=entry_url,
                            status="skipped_duplicate",
                            detail="站内已存在相同链接或标题，已跳过",
                        )
                    )
                    continue

        try:
            meta = extract_url_metadata(
                entry_url,
                use_jina_fallback=True,
                ai_enrich=ai_enrich,
                categories=categories_ctx,
                tags=tags_ctx,
            )
        except HTTPException as exc:
            failed += 1
            results.append(
                FeedSyncEntryResult(
                    title=entry_title or entry_url,
                    url=entry_url,
                    status="failed",
                    detail=str(exc.detail),
                )
            )
            continue

        final_title = (meta.title or entry_title or entry_url)[:250]
        final_author = (meta.author or entry.author or feed_name)[:100]
        final_summary = meta.summary or entry.summary or f"来自订阅源「{feed_name}」，待人工核验。"
        final_content = meta.content if meta.content_valid else ""
        display_mode = "full_text" if meta.content_valid else "link_only"
        final_primary_cat_id = meta.suggested_primary_category_id or default_cat_id
        final_tags = list(dict.fromkeys([*(meta.suggested_tags or []), *default_tags_list]))
        final_tags = [t for t in final_tags if t in valid_tag_ids_by_name][:3]

        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO resources (
                        title, raw_content, summary, author, source_url,
                        content_type, display_mode, review_status, curation_source,
                        primary_category_id, tags
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending_review', 'workflow', %s, %s)
                    RETURNING id
                    """,
                    (
                        final_title,
                        final_content,
                        final_summary,
                        final_author,
                        meta.url or entry_url,
                        meta.suggested_content_type or "article",
                        display_mode,
                        final_primary_cat_id,
                        final_tags,
                    ),
                )
                rid = cur.fetchone()[0]
                for tname in final_tags:
                    cur.execute(
                        "INSERT INTO resource_tags (resource_id, tag_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                        (rid, valid_tag_ids_by_name[tname]),
                    )
            conn.commit()

        inserted += 1
        results.append(
            FeedSyncEntryResult(
                title=final_title,
                url=meta.url or entry_url,
                status="inserted_pending",
                resource_id=rid,
                extraction_method=meta.extraction_method,
                detail=f"已进入待核验队列（{display_mode} / {meta.extraction_method}）",
            )
        )

    status_summary = f"新增 {inserted} 篇待核验 · 跳过 {skipped} 篇重复" + (f" · 失败 {failed} 篇" if failed else "")
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE rss_sources SET last_fetched_at = CURRENT_TIMESTAMP, last_status = %s WHERE id = %s",
                (status_summary[:250], fid),
            )
        conn.commit()

    return FeedSyncResponse(
        feed_id=fid,
        feed_name=feed_name,
        fetched=len(entries),
        inserted_pending=inserted,
        skipped_duplicate=skipped,
        failed=failed,
        entries=results,
    )
