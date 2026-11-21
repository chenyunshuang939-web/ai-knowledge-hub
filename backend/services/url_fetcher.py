import html
import ipaddress
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from typing import List, Optional

from fastapi import HTTPException

from schemas import UrlMetadataResponse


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


def _validate_extracted_body(markdown_text: str) -> tuple[bool, str]:
    compact = re.sub(r"\s+", "", markdown_text)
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


def extract_url_metadata(raw_url: str) -> UrlMetadataResponse:
    clean_url = raw_url.strip()
    _validate_public_url(clean_url)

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
