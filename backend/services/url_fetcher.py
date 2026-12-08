import html
import ipaddress
import os
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException

from schemas import UrlMetadataResponse
from services.rag_service import call_deepseek_json, get_rag_config

try:
    import trafilatura
except ImportError:  # pragma: no cover - 可选降级至内置 HTMLParser
    trafilatura = None


class _HeadMetaParser(HTMLParser):
    """提取网页 <title>、OpenGraph/meta 标签与可读 Markdown 正文（兜底解析器）。"""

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
        return _normalize_markdown(raw)


_BAD_SHELL_MARKERS = (
    "enable javascript",
    "please enable cookies",
    "just a moment...",
    "access denied",
    "403 forbidden",
    "404 not found",
    "checking your browser",
    "attention required! | cloudflare",
)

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


def _normalize_markdown(raw: str, max_chars: int = 50000) -> str:
    lines = [line.rstrip() for line in (raw or "").replace("\r\n", "\n").splitlines()]
    normalized = "\n".join(lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized).strip()
    if len(normalized) > max_chars:
        normalized = normalized[:max_chars].rstrip() + "\n\n..."
    return normalized


def _validate_extracted_body(markdown_text: str) -> tuple[bool, str]:
    compact = re.sub(r"\s+", "", markdown_text or "")
    if len(compact) < 120:
        return False, "网页未提取到足够的正文内容（可能是动态渲染页或视频页），建议选择“仅展示外链”或手动粘贴正文"
    lowered = markdown_text.lower()
    if any(marker in lowered for marker in _BAD_SHELL_MARKERS) and len(compact) < 600:
        return False, "网页返回了反爬校验或错误提示壳页面，未保存该正文"
    return True, "已提取并校验网页正文排版，可直接站内阅读"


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


def _extract_with_trafilatura(html_text: str, final_url: str) -> Tuple[str, dict]:
    """第 1 级：使用 trafilatura 剥离导航/广告并抽取高信噪比 Markdown 正文与元数据。"""
    if trafilatura is None or not html_text.strip():
        return "", {}
    try:
        md = trafilatura.extract(
            html_text,
            url=final_url,
            output_format="markdown",
            include_links=False,
            include_tables=True,
            include_comments=False,
            favor_recall=True,
        )
        meta_obj = trafilatura.extract_metadata(html_text, default_url=final_url)
        meta_dict = {}
        if meta_obj is not None:
            meta_dict = {
                "title": _clean_text(getattr(meta_obj, "title", "") or ""),
                "author": _clean_text(getattr(meta_obj, "author", "") or ""),
                "description": _clean_text(getattr(meta_obj, "description", "") or ""),
                "sitename": _clean_text(getattr(meta_obj, "sitename", "") or ""),
            }
        return _normalize_markdown(md or ""), meta_dict
    except Exception:
        return "", {}


def _fetch_via_jina_reader(target_url: str) -> Tuple[str, str]:
    """第 2 级兜底：通过 Jina Reader (r.jina.ai) 抓取动态 JS 渲染页或轻反爬页面的 Markdown 正文。"""
    jina_url = f"https://r.jina.ai/{target_url}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "text/plain, text/markdown;q=0.9,*/*;q=0.8",
        "X-Return-Format": "markdown",
    }
    jina_key = os.getenv("JINA_API_KEY", "").strip()
    if jina_key:
        headers["Authorization"] = f"Bearer {jina_key}"

    opener = urllib.request.build_opener(_SafeRedirectHandler())
    req = urllib.request.Request(jina_url, headers=headers)
    try:
        with opener.open(req, timeout=18) as resp:
            if resp.status >= 400:
                return "", ""
            raw_text = _decode_html_bytes(resp.read(1536 * 1024), resp.headers.get_content_charset())
    except Exception:
        return "", ""

    # 若返回体仍是原始 HTML 壳（如测试环境 mock），不按 Jina Markdown 处理
    stripped = raw_text.lstrip()
    if stripped.lower().startswith(("<!doctype", "<html")):
        return "", ""

    jina_title = ""
    title_match = re.search(r"^Title:\s*(.+)$", raw_text, re.MULTILINE)
    if title_match:
        jina_title = _clean_text(title_match.group(1))

    body_marker = "Markdown Content:"
    if body_marker in raw_text:
        body_part = raw_text.split(body_marker, 1)[1]
    else:
        body_part = raw_text

    return jina_title, _normalize_markdown(body_part)


def enrich_metadata_with_ai(
    *,
    title: str,
    author: str,
    summary: str,
    content: str,
    categories: List[Dict],
    tags: List[Dict],
) -> Dict:
    """可选 AI 预整理：基于站内真实 6 主域 × 28 标签，生成结构化中文导读与归类建议。"""
    api_key, base_url, model = get_rag_config()
    if not api_key or api_key == "your_deepseek_api_key_here":
        return {"ai_enriched": False}
    if not (title.strip() or content.strip()):
        return {"ai_enriched": False}

    cat_lines = "\n".join(f"- {c['name']}：{c.get('description', '')}" for c in categories)
    tag_lines = "\n".join(f"- {t['name']}（主域：{'/'.join(t.get('category_names', []))}）：{t.get('description', '')}" for t in tags)

    excerpt = (content or summary or "")[:5500]
    system_prompt = (
        "你是高信噪比个人知识库的策展编辑。请阅读给定文章正文片段，输出严格合法的 JSON：\n"
        "{\n"
        '  "summary": "【讨论问题】...【适合谁】...【为什么值得看】...（100~180字中文，严谨克制，不编造原文未提及内容）",\n'
        '  "primary_category_name": "必须从给定6个主域名称中精确选1个",\n'
        '  "tags": ["从给定二级标签名称中精确选1到3个，允许跨主域关联"],\n'
        '  "chinese_digest": "若原文为英文，用中文提炼 3~5 条结构化核心脉络（Markdown 列表）；若原文已是中文则留空字符串"\n'
        "}\n"
        "严禁发明列表之外的主域或标签名称。"
    )
    user_prompt = (
        f"可选一级主域（只能选 1 个）：\n{cat_lines}\n\n"
        f"可选二级标签（选 1~3 个）：\n{tag_lines}\n\n"
        f"文章标题：{title}\n作者/来源：{author}\n原简介：{summary}\n\n正文节选：\n{excerpt}"
    )

    try:
        result = call_deepseek_json(system_prompt, user_prompt, api_key, base_url, model)
    except HTTPException:
        return {"ai_enriched": False}

    cat_by_name = {c["name"]: c["id"] for c in categories}
    valid_tag_names = {t["name"] for t in tags}

    chosen_cat_name = str(result.get("primary_category_name") or "").strip()
    chosen_cat_id = cat_by_name.get(chosen_cat_name)
    if chosen_cat_id is None:
        chosen_cat_name = ""

    raw_tags = result.get("tags") if isinstance(result.get("tags"), list) else []
    clean_tags = list(dict.fromkeys(str(t).strip() for t in raw_tags if str(t).strip() in valid_tag_names))[:3]

    ai_summary = str(result.get("summary") or "").strip()
    chinese_digest = str(result.get("chinese_digest") or "").strip()

    return {
        "ai_enriched": True,
        "summary": ai_summary,
        "primary_category_id": chosen_cat_id,
        "primary_category_name": chosen_cat_name,
        "tags": clean_tags,
        "chinese_digest": chinese_digest,
    }


def verify_url_accessible(raw_url: str, require_body: bool = False):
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
                    traf_md, _ = _extract_with_trafilatura(html_text, resp.geturl())
                    ok, reason = _validate_extracted_body(traf_md)
                    if not ok:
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


def extract_url_metadata(
    raw_url: str,
    *,
    use_jina_fallback: bool = True,
    ai_enrich: bool = False,
    categories: Optional[List[Dict]] = None,
    tags: Optional[List[Dict]] = None,
) -> UrlMetadataResponse:
    clean_url = raw_url.strip()
    initial_parsed = _validate_public_url(clean_url)

    opener = urllib.request.build_opener(_SafeRedirectHandler())
    request = urllib.request.Request(
        clean_url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        },
    )

    final_url = clean_url
    final_parsed = initial_parsed
    html_text = ""
    direct_error_detail = ""

    try:
        with opener.open(request, timeout=10) as resp:
            final_url = resp.geturl()
            final_parsed = _validate_public_url(final_url)
            content_type_header = resp.headers.get("Content-Type", "")
            if "html" not in content_type_header.lower() and "xml" not in content_type_header.lower():
                raise HTTPException(status_code=400, detail="该链接不是常规网页（如 PDF/图片/文件），请手动填写标题与介绍")
            raw_bytes = resp.read(2048 * 1024)
            html_text = _decode_html_bytes(raw_bytes, resp.headers.get_content_charset())
    except HTTPException:
        raise
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 410):
            raise HTTPException(
                status_code=502,
                detail=f"目标网站返回 HTTP {exc.code}（页面不存在或已失效）",
            )
        direct_error_detail = f"目标网站返回 HTTP {exc.code}（可能限制自动读取）"
    except (urllib.error.URLError, TimeoutError, OSError):
        direct_error_detail = "直连网页超时或连接失败"

    parser = _HeadMetaParser()
    if html_text:
        parser.feed(html_text)
        parser.close()

    traf_md, traf_meta = _extract_with_trafilatura(html_text, final_url)
    html_md = parser.markdown_content if html_text else ""

    title = _clean_text(
        parser.meta.get("og:title")
        or parser.meta.get("twitter:title")
        or parser.page_title
        or traf_meta.get("title")
    )
    author = _clean_text(
        parser.meta.get("author")
        or parser.meta.get("article:author")
        or traf_meta.get("author")
        or parser.meta.get("og:site_name")
        or traf_meta.get("sitename")
        or (final_parsed.hostname or "")
    )
    summary = _clean_text(
        parser.meta.get("og:description")
        or parser.meta.get("description")
        or traf_meta.get("description")
        or parser.meta.get("twitter:description")
    )
    suggested_type = _suggest_content_type(final_parsed, parser.meta.get("og:type", ""))

    # 三级正文抽取优先链：trafilatura -> 内置 HTMLParser -> Jina Reader 渲染兜底
    extracted_md = ""
    extraction_method = "none"
    content_valid = False
    content_warning = ""

    if traf_md:
        ok, warn = _validate_extracted_body(traf_md)
        if ok:
            extracted_md = traf_md
            extraction_method = "trafilatura"
            content_valid = True
            content_warning = "已通过 trafilatura 抽取干净 Markdown 正文，可直接站内阅读"
        else:
            content_warning = warn

    if not content_valid and html_md:
        ok, warn = _validate_extracted_body(html_md)
        if ok:
            extracted_md = html_md
            extraction_method = "html_parser"
            content_valid = True
            content_warning = warn
        elif not content_warning:
            content_warning = warn

    if not content_valid and use_jina_fallback:
        jina_title, jina_md = _fetch_via_jina_reader(final_url)
        if jina_md:
            ok, _ = _validate_extracted_body(jina_md)
            if ok:
                extracted_md = jina_md
                extraction_method = "jina_reader"
                content_valid = True
                content_warning = "已通过 Jina Reader 深度渲染抽取完整 Markdown 正文，可直接站内阅读"
                if jina_title and not title:
                    title = jina_title

    if not content_valid and direct_error_detail:
        raise HTTPException(status_code=502, detail=f"{direct_error_detail}，且深度渲染兜底未获取到正文，请手动填写")

    if not content_valid and not content_warning:
        content_warning = "网页未提取到足够的正文内容，建议选择“仅展示外链”或手动粘贴正文"

    # 可选 AI 预整理与 6×28 自动归类
    suggested_primary_category_id: Optional[int] = None
    suggested_primary_category_name = ""
    suggested_tags: List[str] = []
    ai_enriched = False

    if ai_enrich and categories is not None and tags is not None:
        ai_res = enrich_metadata_with_ai(
            title=title,
            author=author,
            summary=summary,
            content=extracted_md,
            categories=categories,
            tags=tags,
        )
        if ai_res.get("ai_enriched"):
            ai_enriched = True
            if ai_res.get("summary"):
                summary = ai_res["summary"]
            suggested_primary_category_id = ai_res.get("primary_category_id")
            suggested_primary_category_name = ai_res.get("primary_category_name", "")
            suggested_tags = ai_res.get("tags", [])
            chinese_digest = ai_res.get("chinese_digest", "")
            if chinese_digest and extracted_md:
                extracted_md = f"## 中文核心精读\n\n{chinese_digest}\n\n---\n\n{extracted_md}"
            if content_valid:
                content_warning = f"{content_warning} · AI 已生成导读并预选主域与标签"
            else:
                content_warning = f"{content_warning} · AI 已根据简介预选主域与标签"

    return UrlMetadataResponse(
        url=final_url,
        title=title,
        author=author,
        summary=summary,
        suggested_content_type=suggested_type,
        content=extracted_md if content_valid else "",
        content_valid=content_valid,
        content_warning=content_warning,
        extraction_method=extraction_method,
        suggested_primary_category_id=suggested_primary_category_id,
        suggested_primary_category_name=suggested_primary_category_name,
        suggested_tags=suggested_tags,
        ai_enriched=ai_enriched,
    )
