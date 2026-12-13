# 知识精选（AI Knowledge Hub V2.0）

一个面向个人学习与认知建构的高信噪比全栈知识库：围绕**「高质量有洞见知识的直接陈列」**、**「全网优质内容统一汇聚」**与**「对世界、社会及自我认知与实践的圆满性」**构建，融合 **6 大互斥主域 × 28 个跨领域二级标签**、**本地毫秒级混合切片检索（BM25 + RRF）**与 **DeepSeek 可溯源防幻觉 RAG 问答**。

---

## 核心能力（V2.0 已落地）

1. **「6 大互斥主域 × 28 个跨领域二级标签」认知地图**
   - 覆盖 `物质与自然`、`文明与社会`、`财富与价值`、`思维与认知`、`身心与生命`、`精神与大道` 六大核心主域（数据库 `primary_category_id` 严格单选互斥，计数零膨胀），配合 28 个跨主域关联的二级标签，当前已整理入库 **100 篇精选经典内容**。
   - 统一白玉玻璃质感（White-Jade Glassmorphism）轻量化界面，主页导航与「我的收藏与笔记」子视图干净隔离。
2. **统一检索与可溯源 RAG 问答**
   - **Markdown 结构化切片**：对已发布资源自动按标题与段落切分，当前索引 **214 条上下文切片**（待核验草稿严格隔离）。
   - **本地混合检索（BM25 + 文档信号 + RRF 融合排序）**：单入口同时支持多级相关性站内列表搜索、毫秒级切片定位与推荐标签引导。
   - **DeepSeek（`deepseek-flash`）强引用问答**：严格绑定站内 `[S1]` 切片编号并由服务端二次核验，过滤模型幻觉编号；站内无依据问题直接前置拒答（零模型费用）。
3. **单篇正文抽取、安全校验与人工审核闸门**
   - 粘贴原文链接支持 **`trafilatura` + `Jina Reader`** 三级正文 Markdown 抽取及可选 **DeepSeek 6×28 自动预归类**。
   - 内置 SSRF 内网黑名单校验（兼容本地代理 Fake-IP）及硬/软 `404` 反爬壳检测。
   - 保留 `pending_review → published` 人工审核队列与 [workflows/](workflows/README.md)（n8n / Dify 外部采集工作流模板），防止未核验内容直接污染公开检索池。
4. **阅读与个人实践闭环**
   - 站内轻量 `MarkdownRenderer` 排版阅读、URL 查询参数双向同步与单篇直达分享链接、`想看 / 已读·已实践` 打卡、个人实践笔记与个人星级推荐度。

---

## 量化评测与工程校验

- **30 题检索评测基准**（[docs/eval-baseline.json](docs/eval-baseline.json)：25 道站内正例 + 5 道站外必拒答负例，100 篇 / 214 切片）：
  - 纯关键词搜索（`ILIKE`）：`Hit@3 = 0.00%`、`MRR = 0.0000`
  - 文档级推荐（`Doc-Only`）：`Hit@3 = 92.00%`、`Recall@5 = 96.00%`、`MRR = 0.9070`
  - **混合切片 + 文档（`Hybrid BM25+RRF`）**：**`Hit@3 = 100.00%`、`Recall@5 = 100.00%`、`MRR = 0.9533`、`切片溯源率 = 100.00%`**
- **自动化测试与静态检查**：后端 `pytest` 独立测试库回归用例 **10 passed**，前端 `oxlint` **0 警告 0 错误**、`tsc -b && vite build` 通过，配套 GitHub Actions CI（[.github/workflows/ci.yml](.github/workflows/ci.yml)）。

---

## 项目目录结构

| 路径 | 职责 |
| :--- | :--- |
| `frontend/src/` | React + TypeScript 前端（`App.tsx`、`api.ts`、`types.ts`、`urlState.ts`、`index.css` 及 8 个核心组件） |
| `backend/main.py` & `db.py` & `schemas.py` | FastAPI 入口、PostgreSQL 16 自动建表与 Pydantic 数据契约 |
| `backend/routers/` | 模块化路由（`resources.py`、`categories_tags.py`、`interactions.py`、`users.py`） |
| `backend/services/` | 核心算法与工具（`chunker.py`、`recommender.py`、`rag_service.py`、`url_fetcher.py`） |
| `backend/scripts/` | 幂等分类迁移脚本（`migrate_taxonomy_v4.py` 等）与数据扩充脚本 |
| `backend/tests/` | `pytest` 回归测试（`test_api.py`）与检索/RAG 评测脚本（`eval_search.py`、`eval_rag.py`） |
| `docs/` | [PRD.md](docs/PRD.md)、[portfolio-summary.md](docs/portfolio-summary.md)、[ai-workflow-and-pitfalls.md](docs/ai-workflow-and-pitfalls.md)、[eval-baseline.json](docs/eval-baseline.json) |
| `workflows/` | [n8n / Dify 外部采集工作流模板](workflows/README.md) |
| `docker-compose.yml` | PostgreSQL 16 + FastAPI + Nginx 三容器一键编排 |

---

## 快速启动

### 1. 配置环境变量
复制 `.env.example` 为 `.env`，按需填入 `DEEPSEEK_API_KEY`（未配置时本地混合检索与全部基础功能仍可完整运行）：
```powershell
Copy-Item .env.example .env
```

### 2. Docker Compose 一键启动（推荐）
```powershell
docker compose up -d --build
```
- 前端访问地址：`http://localhost:18080`
- 后端接口文档：`http://localhost:8000/docs`

### 3. 本地开发与运行测试
```powershell
# 后端 10 项回归测试（独立测试库 knowledge_test_db，不污染主库）
backend\venv\Scripts\python.exe -m pytest backend/tests -v

# 30 题检索评测基准（Hit@3 / Recall@5 / MRR）
backend\venv\Scripts\python.exe backend/tests/eval_search.py

# 前端静态检查与生产构建
cd frontend
npm run lint
npm run build
```

> 安全说明：`.env` 已在 `.gitignore` 中严格忽略，严禁将任何真实 API Key 提交至代码仓库。
