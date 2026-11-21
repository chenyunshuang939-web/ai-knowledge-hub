# 知识精选（AI Knowledge Hub）

一个以**跨大类交叉具体标签**为主要入口、支持**站内 Markdown 排版阅读**与**入库前链接/正文校验**的精选内容库：帮助人在面对学习、工作、心理与生活困惑时，快速找到真正深刻、经过校验且值得精读的内容。

## 核心能力（Phase 1 已完成）

1. **8 大类 × 36 个交叉细分标签体系**：默认包含「生活」「心理」「工作」「学习」「哲学与精神」「技术与工程」「商业与经济」「人文与社会」，支持新建大类与新建标签；同一具体标签可同时归属多个大类（多对多关联），并支持维护标签的一句话定义与隐藏空标签。
2. **站内 Markdown 排版阅读 + 版权分级展示**：支持「文章」「精选回答」「视频」「想法」四种形式；公有领域原典与开源资料支持 `full_text` 站内全文排版阅读，版权受限内容在遵守版权前提下展示已校验原文链接与结构化中文精读脉络。
3. **链接提取与入库前校验防线**：输入原文链接可一键提取标题、作者、简介与 Markdown 正文；入库默认校验链接可访问性，拦截 SSRF 内网地址、硬 `404` 及表面返回 `200` 的软 `404` 空壳页面。
4. **读者身份、真实评分聚合与评论互动**：支持轻量读者切换/新建；展示真实评分人数、平均分（无人评分时显示“暂无评分”）及“我的评分”，支持按「最新收录 / 评分最高」排序，支持发表与管理个人评论。
5. **待核验队列（Human-in-the-loop）与外部工作流模板**：提供 `workflows/`（n8n JSON 工作流 + Dify Workflow/OpenAPI 工具定义），所有外部工作流采集条目强制进入 `pending_review` 队列，人工在前端点击「核验发布」前不会污染公开列表、分类计数或推荐结果。
6. **纯本地离线困境匹配（`/api/recommend`）与评测体系**：在不接入外部大模型 API 与向量依赖的前提下，通过同义扩展 + 跨字段加权 + 评分加权实现自然语言困境匹配，配套 `pytest` 回归测试（6 passed）与 15 题评测脚本（`Hit@3 = 100.00%`、`MRR = 1.0000`）。

当前阶段严格遵守 [AGENTS.md](AGENTS.md) 约束：不接入外部大模型 API 或向量检索依赖，专注纯关系型数据库、校验防线与核心交互体验。

## 配套文档与作品集材料

| 文档 | 说明 |
| --- | --- |
| [docs/PRD.md](docs/PRD.md) | 产品需求规格说明书（痛点、主路径、功能规格与验收标准） |
| [docs/ai-workflow-and-pitfalls.md](docs/ai-workflow-and-pitfalls.md) | 工程踩坑实录（SQL 计数翻倍、Fake-IP、软 404）与 Prompt 模板沉淀 |
| [docs/portfolio-summary.md](docs/portfolio-summary.md) | 代表性实践作品说明（业务问题、个人独立工作、AI 协同与排错） |
| [docs/product-plan.md](docs/product-plan.md) | 分步开发路线与技术债治理记录 |
| [docs/eval-baseline.json](docs/eval-baseline.json) | 15 道真实困惑检索基线评测数据集 |
| [workflows/README.md](workflows/README.md) | n8n / Dify 外部采集与工具调用工作流模板说明 |

## 认识项目文件

| 文件 | 用途 |
| --- | --- |
| `frontend/src/App.tsx` | 两级标签导航、Markdown 排版阅读器、读者切换、评分/评论、收录校验表单 |
| `frontend/src/types.ts` | 与后端 Pydantic 模型对齐的 TypeScript 类型定义 |
| `backend/main.py` | FastAPI 接口、网页正文提取/校验、自动建表与平滑迁移（`ensure_schema`） |
| `backend/tests/test_api.py` | 基于独立测试库 `knowledge_test_db` 的 `pytest` 接口回归测试 |
| `backend/tests/eval_search.py` | Phase 1 纯关键词检索 vs 交叉标签引导检索评测脚本（`Hit@3` / `MRR`） |
| `docker-compose.yml` | 数据库 + 后端 + 前端 Nginx 一键全栈容器编排 |
| `.github/workflows/ci.yml` | GitHub Actions 自动运行后端 `pytest` 与前端 `lint` / `tsc` / `build` |

## 启动方式

### 方式一：全栈 Docker Compose 一键启动（推荐展示用）
确保 Docker Desktop 已启动，在项目根目录运行：
```powershell
docker compose up -d --build
```
- 前端访问地址：`http://localhost:18080`
- 后端接口文档：`http://localhost:8000/docs`

### 方式二：本地前后端热更新开发
1. 仅启动数据库：`docker compose up -d db`
2. 安装并启动后端：
   ```powershell
   backend\venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
   backend\venv\Scripts\python.exe -m uvicorn main:app --app-dir backend --reload --port 8000
   ```
3. 另开终端启动前端（`http://localhost:5173`）：
   ```powershell
   cd frontend
   npm install
   npm run dev -- --port 5173
   ```

## 运行测试与评测基线（需先启动 PostgreSQL）

```powershell
# 运行后端自动化测试（自动隔离使用 knowledge_test_db，不污染主库数据）
backend\venv\Scripts\python.exe -m pytest backend/tests -v

# 运行 15 题检索基线评测（Hit@3 与 MRR）
backend\venv\Scripts\python.exe backend/tests/eval_search.py

# 运行前端静态检查与构建
cd frontend
npm run lint
npm run build
```

当前为本地/原型演示版本，尚未接入密码认证与公开部署权限隔离；公开部署前需先完成用户鉴权改造。
