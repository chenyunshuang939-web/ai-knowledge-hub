import re
from typing import List, Tuple

HEADING_RE = re.compile(r"^(#{1,4})\s+(.+)$")


def _extract_sections(clean_body: str) -> List[Tuple[str, str]]:
    """按 Markdown 标题（兼容单换行与空行写法，跳过代码块）与空行拆分为段落单元。"""
    paragraphs: List[Tuple[str, str]] = []
    current_heading = "正文导读"
    para_lines: List[str] = []
    in_code = False

    def flush_para():
        if para_lines:
            text = "\n".join(para_lines).strip()
            if text:
                paragraphs.append((current_heading, text))
            para_lines.clear()

    for line in clean_body.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code = not in_code
            para_lines.append(line)
            continue

        if not in_code:
            heading_match = HEADING_RE.match(stripped)
            if heading_match:
                flush_para()
                current_heading = heading_match.group(2).strip()[:200]
                continue
            if not stripped:
                flush_para()
                continue

        para_lines.append(line)

    flush_para()
    return paragraphs


def split_markdown_into_chunks(
    title: str,
    summary: str,
    content: str,
    tags: List[str],
    target_chars: int = 420,
    max_chars: int = 580,
) -> List[Tuple[str, str, str]]:
    """将资源按 Markdown 标题与段落切分为上下文增强切片 (heading, content, search_text)。"""
    clean_body = (content or "").replace("\r\n", "\n").strip()
    clean_summary = (summary or "").strip()
    tag_line = " ".join(f"#{t}" for t in tags if t.strip())

    raw_chunks: List[Tuple[str, str]] = []
    if clean_body:
        current_heading = "正文导读"
        buffer: List[str] = []
        buffer_len = 0

        def flush_buffer():
            nonlocal buffer, buffer_len
            if buffer:
                joined = "\n\n".join(buffer).strip()
                if joined:
                    raw_chunks.append((current_heading, joined))
                buffer = []
                buffer_len = 0

        for heading, block in _extract_sections(clean_body):
            if heading != current_heading:
                flush_buffer()
                current_heading = heading

            if len(block) > max_chars:
                flush_buffer()
                sentences = re.split(r"(?<=[。！？.!?\n])", block)
                sub_buf = ""
                for sent in sentences:
                    if not sent:
                        continue
                    if len(sub_buf) + len(sent) > max_chars and sub_buf:
                        raw_chunks.append((current_heading, sub_buf.strip()))
                        sub_buf = sent
                    else:
                        sub_buf += sent
                if sub_buf.strip():
                    raw_chunks.append((current_heading, sub_buf.strip()))
                continue

            if buffer and buffer_len + len(block) + 2 > target_chars:
                flush_buffer()
            buffer.append(block)
            buffer_len += len(block) + 2

        flush_buffer()

    if not raw_chunks and clean_summary:
        raw_chunks.append(("内容简介", clean_summary))
    elif not raw_chunks and title.strip():
        raw_chunks.append(("标题摘要", title.strip()))

    enriched: List[Tuple[str, str, str]] = []
    for heading, body in raw_chunks:
        search_text = "\n".join(
            part for part in (title.strip(), tag_line, heading, clean_summary[:140], body) if part
        )
        enriched.append((heading[:255], body, search_text))
    return enriched


def sync_resource_chunks(cur, resource_id: int):
    """仅对已核验发布 (published) 的资源重建切片；待核验内容不进入检索切片池。"""
    cur.execute(
        """
        SELECT r.title, COALESCE(r.summary, ''), COALESCE(r.raw_content, ''),
               COALESCE(r.review_status, 'published'),
               COALESCE(
                   ARRAY_AGG(t.name ORDER BY t.name) FILTER (WHERE t.name IS NOT NULL),
                   '{}'::text[]
               ) AS tag_names
        FROM resources r
        LEFT JOIN resource_tags rt ON rt.resource_id = r.id
        LEFT JOIN tags t ON t.id = rt.tag_id
        WHERE r.id = %s
        GROUP BY r.id
        """,
        (resource_id,),
    )
    row = cur.fetchone()
    cur.execute("DELETE FROM resource_chunks WHERE resource_id = %s", (resource_id,))
    if not row:
        return

    title, summary, content, review_status, tags = row[0], row[1], row[2], row[3], list(row[4] or [])
    if review_status != "published":
        return

    chunks = split_markdown_into_chunks(title=title, summary=summary, content=content, tags=tags)
    if not chunks:
        return
    cur.executemany(
        """
        INSERT INTO resource_chunks (resource_id, chunk_index, heading, content, search_text)
        VALUES (%s, %s, %s, %s, %s)
        """,
        [(resource_id, idx, heading, body, search_text) for idx, (heading, body, search_text) in enumerate(chunks)],
    )


def backfill_missing_chunks(cur):
    """为尚未切片的已发布资源补建切片（幂等，用于已有数据库平滑升级）。"""
    cur.execute(
        """
        SELECT r.id
        FROM resources r
        WHERE COALESCE(r.review_status, 'published') = 'published'
          AND NOT EXISTS (
              SELECT 1 FROM resource_chunks rc WHERE rc.resource_id = r.id
          )
        ORDER BY r.id ASC
        """
    )
    missing_ids = [r[0] for r in cur.fetchall()]
    for rid in missing_ids:
        sync_resource_chunks(cur, rid)
