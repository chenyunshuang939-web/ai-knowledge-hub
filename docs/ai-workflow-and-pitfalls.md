# AI 编码踩坑实录与通用 Prompt 沉淀

本文档记录在 `ai-knowledge-hub` 全栈研发过程中真实遇到的工程问题、排查路径、防呆机制，以及面向内容策展与大模型问答的可复用 Prompt 模板。

---

## 一、真实工程踩坑与解决办法（6 个典型案例）

### 坑 1：DeepSeek `deepseek-flash` 默认思考 token 挤占输出上限导致 JSON 截断

**现象**：接入 DeepSeek 生成结构化 JSON 行动清单时，在 `max_tokens=900` 下频繁触发 `DeepSeek 未返回合法 JSON 格式` 报错。

**根因**：模型默认启用了内部思考链（`reasoning_tokens`），推理过程与最终回复共用 `max_tokens` 预算，思考过程耗尽额度后正文 JSON 被拦腰截断。

**解决**：在 `backend/services/rag_service.py` 中对 `flash` 模型显式传参 `"thinking": {"type": "disabled"}` 并将 `max_tokens` 放宽至 `1500`，既消除截断报错，又降低单次调用费用与响应延迟。

### 坑 2：短泛化查询（如“如何学习”）被长句防噪阈值误伤触发拒答

**现象**：输入“如何学习”时触发站内强引用拒答保护，返回空结果。

**根因**：为过滤站外长句噪声，检索逻辑统一要求命中 `≥ 2` 个独立概念词元；而“如何学习”去停用词后仅剩单核心词“学习”，被长句阈值一刀切拦截。

**解决**：在 `backend/services/recommender.py` 中区分短查询与长查询阈值，短查询允许单核心词元 + 强 BM25 召回，长查询保留双独立词元门禁，并在 `backend/tests/test_api.py` 中锁定回归用例。

### 坑 3：SQL 多表 `LEFT JOIN` 引发的笛卡尔积计数翻倍

**现象**：一篇文章同时挂了 3 个标签、有 2 条评分和 2 条评论时，直接把 `resource_tags`、`ratings`、`comments` 写在同一层 `LEFT JOIN` 里会导致 `COUNT(ratings.id)` 变成 `3 × 2 = 6`。

**根因**：1-to-N 关系在同一个扁平 `JOIN` 查询里会相互相乘。

**解决**：在 `backend/routers/resources.py` 的 `_query_resources` 中，把评分聚合（`rat`）和评论计数（`cmt`）拆成独立的按 `resource_id` 分组子查询，再与主表左连接；并在 `backend/tests/test_api.py` 的 `test_ratings_comments_and_no_join_fanout` 中加入 **3 标签 + 2 评分 + 2 评论** 回归断言。

### 坑 4：Windows 代理 Fake-IP（`198.18.0.0/15`）触发 SSRF 防护误杀

**现象**：为防止 `POST /api/metadata/fetch` 被用于探测内网服务（SSRF），最初校验了 `not ip_obj.is_global or ip_obj.is_private`。结果在本机开启代理 TUN/Fake-IP 模式时，外网域名被解析为 `198.18.0.96`，被 Python `ipaddress` 判定为非公网从而拦截。

**排查**：通过 `socket.getaddrinfo('example.com', 443)` 定位到真实返回 IP 为 `198.18.0.96`（属于 RFC 2544 基准测试网段，常被本地代理工具用作 Fake-IP 映射）。

**解决**：改为显式拦截真正的危险本地与内网段（`127.0.0.0/8`、`10.0.0.0/8`、`172.16.0.0/12`、`192.168.0.0/16`、`169.254.0.0/16`、`0.0.0.0/8`、`::1`、`fc00::/7`、`fe80::/10` 及 `localhost`/`*.local`），既保留 SSRF 防护，又兼容本地代理环境。

### 坑 5：网站“软 404”返回 HTTP 200 导致死链绕过状态码检查

**现象**：部分站点在收到浏览器 `User-Agent` 访问不存在页面时，不返回 `404`，而是返回 `HTTP 200` 的极简导航壳页面。仅靠 `resp.status < 400` 无法识别这类假成功页面。

**排查**：对比不同 `User-Agent` 返回体后，发现失效页正文提取长度仅几十字符，或包含 `Just a moment... Enable JavaScript` 等反爬占位提示。

**解决**：在 `verify_url_accessible` 与 `_validate_extracted_body` 中增加内容级校验——`full_text` 模式下自动解析提取 HTML 正文，拦截有效字符数 `< 120` 或命中反爬壳标记的响应，并在测试套件中显式覆盖硬 `404` 与软 `404` 双场景。

### 坑 6：早期标准网页缺少 `<body>` 标签导致正文提取为空

**现象**：部分老式静态博客在表格布局外未显式写 `<body>` 标签，导致原本只收集 `<body>` 内文本的 `HTMLParser` 输出为空。

**解决**：将解析器改为跟踪 `_in_head` 状态，在退出 `<head>` 后即开始安全收集可见正文块，避免漏抓经典长文。

---

## 二、通用 Prompt 模板沉淀（内容策展与强引用 RAG）

### 模板 1：精选内容结构化导读与 6×28 归类 Prompt

```text
你是高信噪比个人知识库的策展编辑。请基于以下原文标题、来源与正文片段，输出严谨、克制、不夸大的中文 JSON：
1. 严格依据给定原文信息总结，禁止编造原文未提及的结论或数据。
2. summary 按【讨论问题】【适合谁】【为什么值得看】结构输出（100~180字）。
3. primary_category_name 必须从给定 6 个主域名称中精确选 1 个。
4. tags 从给定 28 个二级标签中精确选 1~3 个，允许跨主域关联，严禁发明体系外标签。
```

### 模板 2：知识库困境问答强引用 RAG Prompt（防幻觉约束）

```text
你是「知识精选」的问题解决助手。用户正在面临一个具体困惑，请仅依据检索到的站内精选内容片段回答：
1. 若检索片段足以回应问题，输出严格合法的 JSON（summary 与 action_items），每条建议必须绑定真实切片编号 citation_indices。
2. 服务端将二次校验每个引用编号是否在合法切片范围内，过滤掉任何模型编造的越界编号。
3. 若站内现有内容不足以回答该问题，直接输出 refused=true 并诚实说明暂未覆盖，严禁脱离站内资料自由发挥编造。
```
