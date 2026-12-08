import io
import socket
import urllib.error

import main


def test_health_and_initial_seed(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}

    cats = client.get("/api/categories")
    assert cats.status_code == 200
    assert len(cats.json()) == 6

    users = client.get("/api/users")
    assert users.status_code == 200
    assert any(u["username"] == "default" for u in users.json())


def test_cross_category_tags_and_filtering(client):
    cats = client.get("/api/categories").json()
    study_id = next(c["id"] for c in cats if "思维与认知" in c["name"])
    work_id = next(c["id"] for c in cats if "身心与生命" in c["name"])
    spirit_id = next(c["id"] for c in cats if "精神与大道" in c["name"])

    # 创建跨两个大类的标签（未指定单主域时兼容多主域挂载）
    tag_res = client.post(
        "/api/tags",
        json={
            "name": "注意力管理",
            "description": "保护深度思考时间",
            "category_ids": [study_id, work_id],
        },
    )
    assert tag_res.status_code == 200
    tag_id = tag_res.json()["id"]
    assert set(tag_res.json()["category_ids"]) == {study_id, work_id}

    # 收录内容并挂载该标签（无主域兜底）
    r = client.post(
        "/api/resources",
        json={
            "title": "Maker Schedule",
            "content": "这是一段足够长的测试正文内容，用于验证站内全文模式。",
            "summary": "保护大块专注时间",
            "author": "Paul Graham",
            "content_type": "article",
            "display_mode": "full_text",
            "tags": ["注意力管理"],
        },
    )
    assert r.status_code == 200
    rid = r.json()["id"]

    # 两个大类下都应查到同一篇文章
    for cid in (study_id, work_id):
        items = client.get(f"/api/resources?category_id={cid}").json()
        assert [x["id"] for x in items] == [rid]

    # 单主域 + 跨主域双向标签测试：主域在「审美体验」，但打上归属「自我构建」的标签
    r2 = client.post(
        "/api/resources",
        json={
            "title": "《传习录》单主域测试",
            "content": "这是一段用于验证单主域互斥与跨领域标签双向链接的测试正文。",
            "summary": "测试单主域",
            "author": "王阳明",
            "content_type": "article",
            "display_mode": "full_text",
            "primary_category_id": spirit_id,
            "tags": ["注意力管理"],
        },
    )
    assert r2.status_code == 200
    r2_data = r2.json()
    assert r2_data["primary_category_id"] == spirit_id
    assert "精神与大道" in r2_data["primary_category_name"]
    # 主域筛选严格互斥：仅出现在主域 spirit_id 下，不会污染 work_id
    assert r2_data["id"] in [x["id"] for x in client.get(f"/api/resources?category_id={spirit_id}").json()]
    assert r2_data["id"] not in [x["id"] for x in client.get(f"/api/resources?category_id={work_id}").json()]
    # 跨主域标签可双向桥接出两篇文章
    assert set(x["id"] for x in client.get("/api/resources?tag=注意力管理").json()) == {rid, r2_data["id"]}

    # 更新标签定义
    upd = client.put(f"/api/tags/{tag_id}", json={"description": "对抗碎片化的时间管理"})
    assert upd.status_code == 200
    assert upd.json()["description"] == "对抗碎片化的时间管理"


def test_resource_validation_edit_and_search(client):
    # full_text 过短正文被拦截
    bad_full = client.post(
        "/api/resources",
        json={"title": "空正文", "content": "太短", "display_mode": "full_text", "tags": []},
    )
    assert bad_full.status_code == 400

    # link_only 缺少链接或非 http 协议被拦截
    bad_link = client.post(
        "/api/resources",
        json={"title": "缺链接", "content": "", "display_mode": "link_only", "source_url": "ftp://a.com"},
    )
    assert bad_link.status_code == 400

    # 正常 link_only + 编辑升级为 full_text
    created = client.post(
        "/api/resources",
        json={
            "title": "初始外链标题",
            "summary": "推荐理由",
            "author": "原作者",
            "source_url": "https://example.com/essay",
            "content_type": "video",
            "display_mode": "link_only",
            "tags": ["Python"],
        },
    )
    assert created.status_code == 200
    rid = created.json()["id"]

    edited = client.put(
        f"/api/resources/{rid}",
        json={
            "title": "更新后标题",
            "content": "补充完整的可读正文内容，用于验证编辑功能正常。",
            "summary": "更新后的推荐理由",
            "author": "新作者",
            "source_url": "https://example.com/essay",
            "content_type": "article",
            "display_mode": "full_text",
            "tags": ["Python", "写作与表达"],
        },
    )
    assert edited.status_code == 200
    assert edited.json()["title"] == "更新后标题"
    assert set(edited.json()["tags"]) == {"Python", "写作与表达"}

    found_by_author = client.get("/api/resources?q=新作者").json()
    assert len(found_by_author) == 1 and found_by_author[0]["id"] == rid


def test_ratings_comments_and_no_join_fanout(client):
    u1 = client.get("/api/users").json()[0]["id"]
    u2 = client.post("/api/users", json={"username": "读者B"}).json()["id"]

    # 创建带 3 个标签的文章，验证不会因为多标签导致评分/评论计数翻倍
    res = client.post(
        "/api/resources",
        json={
            "title": "多标签防翻倍测试",
            "content": "这是一段用于测试多表聚合不发生笛卡尔积翻倍的正文内容。",
            "display_mode": "full_text",
            "tags": ["标签1", "标签2", "标签3"],
        },
    )
    assert res.status_code == 200
    rid = res.json()["id"]

    # 评分边界校验
    assert client.put(f"/api/resources/{rid}/rating", json={"user_id": u1, "score": 0}).status_code == 400
    assert client.put(f"/api/resources/{rid}/rating", json={"user_id": u1, "score": 6}).status_code == 400

    # u1 评 5 分 -> 改 4 分，人数保持 1
    r1 = client.put(f"/api/resources/{rid}/rating", json={"user_id": u1, "score": 5}).json()
    assert r1["rating_count"] == 1 and r1["avg_score"] == 5.0
    r2 = client.put(f"/api/resources/{rid}/rating", json={"user_id": u1, "score": 4}).json()
    assert r2["rating_count"] == 1 and r2["avg_score"] == 4.0

    # u2 评 2 分 -> 人数 2，平均 3.0
    r3 = client.put(f"/api/resources/{rid}/rating", json={"user_id": u2, "score": 2}).json()
    assert r3["rating_count"] == 2 and r3["avg_score"] == 3.0 and r3["my_score"] == 2

    # 空白评论拦截 & 两人各发 1 条评论
    assert client.post(f"/api/resources/{rid}/comments", json={"user_id": u1, "content": "   "}).status_code == 400
    c1 = client.post(f"/api/resources/{rid}/comments", json={"user_id": u1, "content": "评论一"}).json()
    c2 = client.post(f"/api/resources/{rid}/comments", json={"user_id": u2, "content": "评论二"}).json()

    # 核心断言：3 个标签 + 2 条评分 + 2 条评论，聚合计数必须精确为 2 和 2
    listed_u1 = client.get(f"/api/resources?user_id={u1}").json()
    target = next(x for x in listed_u1 if x["id"] == rid)
    assert len(target["tags"]) == 3
    assert target["rating_count"] == 2
    assert target["avg_score"] == 3.0
    assert target["my_score"] == 4
    assert target["comment_count"] == 2

    # 非作者不能删评论（403），作者本人可以删（200）
    assert client.delete(f"/api/comments/{c1['id']}?user_id={u2}").status_code == 403
    assert client.delete(f"/api/comments/{c1['id']}?user_id={u1}").status_code == 200
    assert client.delete(f"/api/comments/{c2['id']}?user_id={u2}").status_code == 200

    # 删除文章后确认彻底清理
    assert client.delete(f"/api/resources/{rid}").status_code == 200
    assert client.get(f"/api/resources/{rid}/comments").status_code == 404


def test_metadata_fetch_ssrf_fake_ip_and_body_validation(client, monkeypatch):
    # 1. SSRF 拦截内网/本地/非法协议
    for blocked in ("http://127.0.0.1:8000", "http://localhost:5173", "http://192.168.1.1", "ftp://example.com"):
        r = client.post("/api/metadata/fetch", json={"url": blocked})
        assert r.status_code == 400

    # 2. Fake-IP (198.18.0.0/15) 不应被误拦截，且能提取无 <body> 标签页面的正文
    monkeypatch.setattr(
        main.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("198.18.0.96", port))],
    )

    class _FakeResp:
        def __init__(self, url: str, html_body: str, status: int = 200):
            self._url = url
            self._bytes = html_body.encode("utf-8")
            self.status = status
            self.headers = self

        def geturl(self):
            return self._url

        def get(self, key, default=""):
            return "text/html; charset=utf-8" if key.lower() == "content-type" else default

        def get_content_charset(self):
            return "utf-8"

        def read(self, n=-1):
            return self._bytes[:n] if n > 0 else self._bytes

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    long_article_html = (
        "<html><head><title>Test Essay</title><meta name='author' content='Tester'>"
        "<meta name='description' content='Deep essay summary'></head>"
        "<article><h1>Section One</h1><p>" + ("深度思考内容段落。" * 30) + "</p></article></html>"
    )
    shell_html = "<html><head><title>403</title></head><body>Just a moment... Enable JavaScript</body></html>"

    def _fake_open_factory(html_body: str, raise_404: bool = False):
        class _FakeOpener:
            def open(self, req, timeout=8):
                if raise_404:
                    raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b""))
                return _FakeResp(req.full_url, html_body)

        return _FakeOpener()

    # 正常长文提取通过校验
    monkeypatch.setattr(main.urllib.request, "build_opener", lambda *a: _fake_open_factory(long_article_html))
    ok_meta = client.post("/api/metadata/fetch", json={"url": "https://example.org/good"}).json()
    assert ok_meta["title"] == "Test Essay"
    assert ok_meta["author"] == "Tester"
    assert ok_meta["content_valid"] is True
    assert "# Section One" in ok_meta["content"]

    # 软 404 / 反爬壳页在 metadata 中标记 content_valid=False，在 verify_url=True + full_text 下被拦截
    monkeypatch.setattr(main.urllib.request, "build_opener", lambda *a: _fake_open_factory(shell_html))
    bad_meta = client.post("/api/metadata/fetch", json={"url": "https://example.org/shell"}).json()
    assert bad_meta["content_valid"] is False
    assert bad_meta["content"] == ""

    soft_blocked = client.post(
        "/api/resources",
        json={
            "title": "Soft 404",
            "content": "占位内容正文足够长度测试",
            "source_url": "https://example.org/shell",
            "display_mode": "full_text",
            "verify_url": True,
        },
    )
    assert soft_blocked.status_code == 400

    # 硬 404 在 verify_url=True 下被拦截
    monkeypatch.setattr(main.urllib.request, "build_opener", lambda *a: _fake_open_factory("", raise_404=True))
    hard_blocked = client.post(
        "/api/resources",
        json={
            "title": "Hard 404",
            "source_url": "https://example.org/missing",
            "display_mode": "link_only",
            "verify_url": True,
        },
    )
    assert hard_blocked.status_code == 400


def test_review_queue_approve_and_dilemma_recommend(client):
    # 1) 工作流写入一条待核验条目，以及一条已发布条目
    pending_resp = client.post(
        "/api/resources",
        json={
            "title": "未核验工作流草稿：深度工作节奏",
            "summary": "工作流自动抓取出处，待人工确认",
            "source_url": "https://example.org/draft-focus",
            "content_type": "article",
            "display_mode": "full_text",
            "content": "这是一段经过提取并等待人工核验的正文内容，用于验证未发布内容不会被公开推荐或计入标签统计。",
            "tags": ["时间表", "专注"],
            "review_status": "pending_review",
            "curation_source": "workflow",
            "verify_url": False,
        },
    )
    assert pending_resp.status_code == 200
    pending_item = pending_resp.json()
    assert pending_item["review_status"] == "pending_review"
    assert pending_item["curation_source"] == "workflow"

    pub_resp = client.post(
        "/api/resources",
        json={
            "title": "Maker's Schedule, Manager's Schedule",
            "summary": "解释为什么频繁开会会打断工程师与创作者的连续专注时间。",
            "source_url": "https://paulgraham.com/makersschedule.html",
            "content_type": "article",
            "display_mode": "link_only",
            "tags": ["时间表", "管理者"],
            "review_status": "published",
            "curation_source": "manual",
            "verify_url": False,
        },
    )
    assert pub_resp.status_code == 200
    pub_id = pub_resp.json()["id"]

    # 2) 默认列表与推荐不应泄露待核验条目，pending-count 应返回 1
    assert client.get("/api/resources/pending-count").json()["pending_count"] == 1
    published_titles = [r["title"] for r in client.get("/api/resources").json()]
    assert "Maker's Schedule, Manager's Schedule" in published_titles
    assert "未核验工作流草稿：深度工作节奏" not in published_titles

    pending_list = client.get("/api/resources", params={"status": "pending_review"}).json()
    assert [r["id"] for r in pending_list] == [pending_item["id"]]

    # 3) 本地离线困境匹配只推荐已发布内容，且命中同义标签并附带可解释匹配原因
    rec_resp = client.get("/api/recommend", params={"q": "白天老是被会议打断怎么办", "limit": 5})
    assert rec_resp.status_code == 200
    rec = rec_resp.json()
    assert "时间表" in rec["recommended_tags"]
    assert len(rec["items"]) >= 1
    assert rec["items"][0]["resource"]["id"] == pub_id
    assert len(rec["items"][0]["match_reasons"]) >= 1

    # 4) 人工核验发布后，待核验计数清零且正式列表可见
    approve_resp = client.post(f"/api/resources/{pending_item['id']}/approve")
    assert approve_resp.status_code == 200
    assert approve_resp.json()["review_status"] == "published"
    assert client.get("/api/resources/pending-count").json()["pending_count"] == 0

    published_after = [r["title"] for r in client.get("/api/resources").json()]
    assert "未核验工作流草稿：深度工作节奏" in published_after


def test_single_resource_deeplink_and_user_bookmarks(client):
    users = client.get("/api/users").json()
    u1_id = users[0]["id"]
    u2_id = client.post("/api/users", json={"username": "读者B"}).json()["id"]

    # 创建两篇已发布资源（其中一篇带 3 标签 + 评分 + 评论，验证无 JOIN 放大）
    r1 = client.post(
        "/api/resources",
        json={
            "title": "单篇直达测试文章 A",
            "content": "这是一篇用于验证单篇直达查询和个人实践闭环的详细正文内容。",
            "tags": ["专注", "时间表", "效率"],
            "verify_url": False,
        },
    ).json()
    r2 = client.post(
        "/api/resources",
        json={
            "title": "想看列表文章 B",
            "content": "另一篇用于验证个人想看列表筛选与已读打卡状态切换的正文内容。",
            "tags": ["阅读"],
            "verify_url": False,
        },
    ).json()

    # 1) 单篇直达接口 GET /api/resources/{id} 与 404 检查
    single = client.get(f"/api/resources/{r1['id']}", params={"user_id": u1_id})
    assert single.status_code == 200
    assert single.json()["title"] == "单篇直达测试文章 A"
    assert single.json()["bookmark_status"] is None
    assert client.get("/api/resources/999999").status_code == 404

    # 给 r1 加两条评分和两条评论，确认再叠加 bookmark 不会放大计数
    client.put(f"/api/resources/{r1['id']}/rating", json={"user_id": u1_id, "score": 5})
    client.put(f"/api/resources/{r1['id']}/rating", json={"user_id": u2_id, "score": 3})
    client.post(f"/api/resources/{r1['id']}/comments", json={"user_id": u1_id, "content": "评论1"})
    client.post(f"/api/resources/{r1['id']}/comments", json={"user_id": u2_id, "content": "评论2"})

    # 2) 用户1 收藏 r2 为想看 (to_read)，收藏 r1 为已读已实践 (done) + 实践笔记
    bm_bad = client.put(
        f"/api/resources/{r1['id']}/bookmark",
        json={"user_id": u1_id, "status": "invalid", "note": "x"},
    )
    assert bm_bad.status_code == 400

    bm1 = client.put(
        f"/api/resources/{r1['id']}/bookmark",
        json={"user_id": u1_id, "status": "done", "note": "已用时间块实践两天，有效"},
    )
    assert bm1.status_code == 200
    assert bm1.json()["bookmark_status"] == "done"
    assert bm1.json()["bookmark_note"] == "已用时间块实践两天，有效"

    bm2 = client.put(
        f"/api/resources/{r2['id']}/bookmark",
        json={"user_id": u1_id, "status": "to_read", "note": ""},
    )
    assert bm2.status_code == 200

    # 3) 汇总统计、按状态筛选、用户隔离与计数一致性
    summary_u1 = client.get("/api/bookmarks/summary", params={"user_id": u1_id}).json()
    assert summary_u1 == {"total": 2, "to_read": 1, "done": 1}
    summary_u2 = client.get("/api/bookmarks/summary", params={"user_id": u2_id}).json()
    assert summary_u2 == {"total": 0, "to_read": 0, "done": 0}

    done_rows = client.get("/api/resources", params={"user_id": u1_id, "bookmark": "done"}).json()
    assert len(done_rows) == 1
    assert done_rows[0]["id"] == r1["id"]
    assert done_rows[0]["rating_count"] == 2
    assert done_rows[0]["comment_count"] == 2
    assert done_rows[0]["bookmark_note"] == "已用时间块实践两天，有效"

    to_read_rows = client.get("/api/resources", params={"user_id": u1_id, "bookmark": "to_read"}).json()
    assert [r["id"] for r in to_read_rows] == [r2["id"]]

    u2_all = client.get("/api/resources", params={"user_id": u2_id, "bookmark": "all"}).json()
    assert u2_all == []

    # 4) 取消收藏后计数更新
    del_bm = client.delete(f"/api/resources/{r1['id']}/bookmark", params={"user_id": u1_id})
    assert del_bm.status_code == 200
    assert del_bm.json()["bookmark_status"] is None
    assert client.get("/api/bookmarks/summary", params={"user_id": u1_id}).json() == {
        "total": 1,
        "to_read": 1,
        "done": 0,
    }


def test_chunk_indexing_isolation_and_hybrid_grounding(client):
    # 1) 待核验内容不得进入切片索引池
    pending = client.post(
        "/api/resources",
        json={
            "title": "草稿切片隔离测试",
            "content": "## 草稿小节\n这是一段尚未经过人工审核核验的工作流草稿正文，不能在正式切片推荐中被命中。",
            "tags": ["工作流"],
            "review_status": "pending_review",
            "curation_source": "workflow",
            "verify_url": False,
        },
    ).json()
    stats0 = client.get("/api/chunks/stats").json()
    assert stats0["total_chunks"] == 0
    assert stats0["indexed_resources"] == 0

    # 2) 已发布的多章节长文应自动切出多个上下文增强切片
    long_markdown = (
        "## 引言：为什么要保护连续注意力\n"
        + ("碎片化沟通会打断深度思考的建立过程。" * 15)
        + "\n\n## 核心实战：两小时免打扰时间块\n"
        + ("每天固定在上午预留两小时关闭即时通讯与弹窗提醒，专门攻克核心编程难题与复盘笔记。" * 10)
    )
    pub = client.post(
        "/api/resources",
        json={
            "title": "深度专注实战手记",
            "summary": "关于如何保护整块工作时间的实践笔记。",
            "content": long_markdown,
            "tags": ["注意力管理"],
            "review_status": "published",
            "verify_url": False,
        },
    ).json()
    stats1 = client.get("/api/chunks/stats").json()
    assert stats1["indexed_resources"] == 1
    assert stats1["total_chunks"] >= 2

    # 3) 混合检索能精准命中深层章节切片并返回 matched_chunks 引用依据
    rec = client.get(
        "/api/recommend",
        params={"q": "如何关闭即时通讯弹窗留出免打扰时间块攻克难题", "mode": "hybrid"},
    ).json()
    assert rec["refused"] is False
    assert len(rec["items"]) >= 1
    top = rec["items"][0]
    assert top["resource"]["id"] == pub["id"]
    assert len(top["matched_chunks"]) >= 1
    assert "时间块" in top["matched_chunks"][0]["heading"]
    assert "免打扰" in top["matched_chunks"][0]["snippet"] or "即时通讯" in top["matched_chunks"][0]["snippet"]

    # 4) 无关超纲问题应触发拒答保护，避免强行拼凑无关文章
    neg = client.get("/api/recommend", params={"q": "特斯拉汽车双离合变速箱漏油怎么维修"}).json()
    assert neg["refused"] is True
    assert neg["items"] == []
    assert len(neg["refusal_message"]) > 0

    # 5) 待核验条目审批发布后应自动补建切片
    assert client.post(f"/api/resources/{pending['id']}/approve").status_code == 200
    stats2 = client.get("/api/chunks/stats").json()
    assert stats2["indexed_resources"] == 2
    assert stats2["total_chunks"] > stats1["total_chunks"]


def test_rag_ask_grounded_citations_and_refusal(client, monkeypatch):
    import json as _json
    from services import rag_service

    pub = client.post(
        "/api/resources",
        json={
            "title": "Maker's Schedule, Manager's Schedule",
            "summary": "解释为什么频繁开会会打断连续专注时间，建议将会议集中排期。",
            "content": "## 保护创造者时间表\n频繁碎片化的会议会直接毁掉工程师半天的深度编程时间，建议采用办公时间集中处理沟通。",
            "tags": ["注意力管理", "时间表"],
            "review_status": "published",
            "verify_url": False,
        },
    ).json()

    # 1) 未配置 DEEPSEEK_API_KEY 时对命中问题返回 503，对超纲题直接前置拒答（不调用大模型）
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    assert client.get("/api/rag/status").json()["configured"] is False

    pre_refusal = client.post("/api/rag/ask", json={"query": "特斯拉汽车双离合变速箱漏油怎么维修"})
    assert pre_refusal.status_code == 200
    assert pre_refusal.json()["refused"] is True

    no_key_resp = client.post("/api/rag/ask", json={"query": "开会总打断深度编程怎么办"})
    assert no_key_resp.status_code == 503

    # 2) 配置假密钥并 Mock DeepSeek 响应，验证引用索引校验（过滤幻觉编号 [99]，保留有效 [1]）
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-mock")
    assert client.get("/api/rag/status").json()["configured"] is True

    class _FakeResp:
        def __init__(self, payload: dict):
            self._raw = _json.dumps(payload, ensure_ascii=False).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return self._raw

    def _mock_llm_valid(*args, **kwargs):
        return _FakeResp(
            {
                "choices": [
                    {
                        "message": {
                            "content": _json.dumps(
                                {
                                    "refused": False,
                                    "refusal_reason": "",
                                    "summary": "会议打断了创造者的连续整块时间 [1]。",
                                    "action_items": [
                                        {
                                            "title": "将沟通集中到固定办公时间",
                                            "detail": "减少白天零散会议，为深度开发留出整段连续时间块。",
                                            "citation_indices": [1, 99],
                                        },
                                        {
                                            "title": "完全无依据建议（应被服务端拦截）",
                                            "detail": "这条只引用了不存在的编号。",
                                            "citation_indices": [99],
                                        },
                                    ],
                                },
                                ensure_ascii=False,
                            )
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr(rag_service.urllib.request, "urlopen", _mock_llm_valid)
    rag_ok = client.post("/api/rag/ask", json={"query": "开会总打断深度编程怎么办"})
    assert rag_ok.status_code == 200
    body = rag_ok.json()
    assert body["refused"] is False
    assert len(body["action_items"]) == 1
    assert body["action_items"][0]["citation_indices"] == [1]
    assert len(body["citations"]) == 1
    assert body["citations"][0]["resource_id"] == pub["id"]

    # 3) 当模型语义判断不相关并输出 refused=true 时，透传拒答原因
    def _mock_llm_refusal(*args, **kwargs):
        return _FakeResp(
            {
                "choices": [
                    {
                        "message": {
                            "content": _json.dumps(
                                {
                                    "refused": True,
                                    "refusal_reason": "站内资料未覆盖该问题，拒绝猜测。",
                                    "summary": "",
                                    "action_items": [],
                                },
                                ensure_ascii=False,
                            )
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr(rag_service.urllib.request, "urlopen", _mock_llm_refusal)
    rag_ref = client.post("/api/rag/ask", json={"query": "开会总打断深度编程怎么办"})
    assert rag_ref.status_code == 200
    assert rag_ref.json()["refused"] is True
    assert "拒绝猜测" in rag_ref.json()["refusal_reason"]

    # 4) 短泛化问题（如 "如何学习"）不应被多词阈值误伤拒答
    study_res = client.post(
        "/api/resources",
        json={
            "title": "如何阅读一本书：四个阅读层次实战指南",
            "summary": "系统讲透高效学习与深度阅读的四个层次。",
            "content": "## 主动阅读\n带着问题做分析阅读和主题阅读，并用笔记构建长期记忆。",
            "tags": ["深度阅读"],
            "review_status": "published",
            "verify_url": False,
        },
    )
    assert study_res.status_code == 200
    short_rec = client.get("/api/recommend", params={"q": "如何学习"}).json()
    assert short_rec["refused"] is False
    assert any("如何阅读一本书" in it["resource"]["title"] for it in short_rec["items"])

    # 5) 关键词搜索支持空格多词拆解跨字段匹配，且单字/弱相关按相关性排序返回而非空拒绝
    multi_kw = client.get("/api/resources", params={"q": "阅读 笔记"}).json()
    assert any("如何阅读一本书" in r["title"] for r in multi_kw)

    single_char = client.get("/api/recommend", params={"q": "读"}).json()
    assert single_char["refused"] is False
    assert len(single_char["items"]) >= 1
    assert any("如何阅读一本书" in it["resource"]["title"] for it in single_char["items"])

    # 6) 归属到某大类的标签内容，按大类名也能召回
    cats = client.get("/api/categories").json()
    psych_cat_id = next(c["id"] for c in cats if "身心与生命" in c["name"])
    psych_res = client.post(
        "/api/resources",
        json={
            "title": "自我接纳练习",
            "content": "当你感到自责和情绪低落时，练习像对待好朋友一样温和对待自己。",
            "tags": ["情绪自省"],
            "primary_category_id": psych_cat_id,
            "verify_url": False,
        },
    )
    assert psych_res.status_code == 200
    cat_rec = client.get("/api/recommend", params={"q": "身心与生命"}).json()
    assert cat_rec["refused"] is False
    assert any("自我接纳练习" in it["resource"]["title"] for it in cat_rec["items"])


def test_jina_fallback_ai_enrich_and_rss_pending_ingestion(client, monkeypatch):
    import json as _json
    from services import rag_service, url_fetcher

    real_getaddrinfo = socket.getaddrinfo

    def _safe_dns(host, port, *args, **kwargs):
        if host in ("localhost", "127.0.0.1"):
            return real_getaddrinfo(host, port, *args, **kwargs)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(url_fetcher.socket, "getaddrinfo", _safe_dns)

    cats = client.get("/api/categories").json()
    think_cat = next(c for c in cats if "思维与认知" in c["name"])
    client.post(
        "/api/tags",
        json={"name": "底层思维模型", "description": "第一性原理与逆向思维", "category_ids": [think_cat["id"]]},
    )

    # 1) 验证 Jina Reader 兜底 + DeepSeek AI 预归类（仅保留合法标签，过滤幻觉标签）
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-mock")

    rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel><title>Insight Blog</title>
      <item>
        <title>First Principles Thinking</title>
        <link>https://blog.example.org/first-principles</link>
        <description>Breaking problems down to basic truths.</description>
      </item>
    </channel></rss>"""

    jina_markdown = (
        "Title: First Principles Thinking\n"
        "URL Source: https://blog.example.org/first-principles\n\n"
        "Markdown Content:\n"
        "## Why First Principles Matter\n\n"
        + ("First principles reasoning decomposes complex assumptions into verifiable physical truths. " * 6)
    )

    class _FakeResp:
        def __init__(self, url: str, body: str, content_type: str = "text/html; charset=utf-8"):
            self._url = url
            self._bytes = body.encode("utf-8")
            self.status = 200
            self._ct = content_type
            self.headers = self

        def geturl(self):
            return self._url

        def get(self, key, default=""):
            return self._ct if key.lower() == "content-type" else default

        def get_content_charset(self):
            return "utf-8"

        def read(self, n=-1):
            return self._bytes[:n] if n > 0 else self._bytes

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class _SmartOpener:
        def open(self, req, timeout=10):
            url = req.full_url
            if url.endswith("/feed.xml"):
                return _FakeResp(url, rss_xml, "application/rss+xml; charset=utf-8")
            if url.startswith("https://r.jina.ai/"):
                return _FakeResp(url, jina_markdown, "text/plain; charset=utf-8")
            # 模拟源站返回 JS 空壳页，触发 Jina Reader 兜底
            return _FakeResp(url, "<html><head><title>JS App</title></head><body><div id='root'></div></body></html>")

    monkeypatch.setattr(main.urllib.request, "build_opener", lambda *a: _SmartOpener())

    def _mock_ai_enrich(*args, **kwargs):
        return _FakeResp(
            "https://api.deepseek.com/chat/completions",
            _json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "content": _json.dumps(
                                    {
                                        "summary": "【讨论问题】如何拆解复杂假设？【适合谁】决策者。【为什么值得看】回归基本公理推演。",
                                        "primary_category_name": "思维与认知",
                                        "tags": ["底层思维模型", "不存在的幻觉标签"],
                                        "chinese_digest": "- 将问题拆解到不可再分的基本事实\n- 从基本事实重新推导方案",
                                    },
                                    ensure_ascii=False,
                                )
                            }
                        }
                    ]
                },
                ensure_ascii=False,
            ),
            "application/json",
        )

    monkeypatch.setattr(rag_service.urllib.request, "urlopen", _mock_ai_enrich)

    meta = client.post(
        "/api/metadata/fetch",
        json={"url": "https://blog.example.org/first-principles", "use_jina_fallback": True, "ai_enrich": True},
    ).json()
    assert meta["content_valid"] is True
    assert meta["extraction_method"] == "jina_reader"
    assert meta["ai_enriched"] is True
    assert meta["suggested_primary_category_id"] == think_cat["id"]
    assert meta["suggested_tags"] == ["底层思维模型"]
    assert "## 中文核心精读" in meta["content"]
    assert "## Why First Principles Matter" in meta["content"]

    # 2) 验证 RSS 订阅源 SSRF 校验、入库 pending_review 隔离与二次同步自动去重
    assert client.post("/api/feeds", json={"name": "Bad", "feed_url": "http://127.0.0.1/rss"}).status_code == 400
    feed = client.post(
        "/api/feeds",
        json={"name": "Insight Blog", "feed_url": "https://blog.example.org/feed.xml", "default_primary_category_id": think_cat["id"]},
    ).json()
    assert feed["name"] == "Insight Blog"

    sync1 = client.post(f"/api/feeds/{feed['id']}/sync", json={"limit": 3, "ai_enrich": True}).json()
    assert sync1["inserted_pending"] == 1
    assert sync1["skipped_duplicate"] == 0
    assert sync1["entries"][0]["extraction_method"] == "jina_reader"

    # 待核验内容严禁出现在公开精选列表
    assert len(client.get("/api/resources?status=published").json()) == 0
    pending_list = client.get("/api/resources?status=pending_review").json()
    assert len(pending_list) == 1
    assert pending_list[0]["display_mode"] == "full_text"
    assert pending_list[0]["primary_category_id"] == think_cat["id"]
    assert pending_list[0]["tags"] == ["底层思维模型"]

    # 二次同步必须自动去重跳过
    sync2 = client.post(f"/api/feeds/{feed['id']}/sync", json={"limit": 3, "ai_enrich": True}).json()
    assert sync2["inserted_pending"] == 0
    assert sync2["skipped_duplicate"] == 1
    _ = url_fetcher


