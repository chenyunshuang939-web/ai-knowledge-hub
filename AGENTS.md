# 项目开发规范 (AGENTS.md)

## 1. 技术栈锁定
- **前端**：React + TypeScript (位于 `frontend/` 目录，端口 `5173`)，保持轻量内联样式或基础 CSS，禁止引入重型 UI 组件库。
- **后端**：Python + FastAPI + Psycopg3 (位于 `backend/` 目录，端口 `8000`)。
- **数据库**：PostgreSQL 16（`pgvector/pgvector:pg16`，运行于 Docker 容器 `ai_hub_postgres`，端口 `5432`）。
- **范围边界（Phase 2）**：允许按需使用 PostgreSQL 切片/全文/向量检索与外部大模型 API（如 DeepSeek），但必须：
  1. 严格通过环境变量（`.env`）注入密钥，严禁硬编码密钥进仓库；
  2. 沿用 `pending_review -> published` 人工核验闸门与强引用（Citations）约束，禁止未核验内容直接入库或无依据自由幻觉输出。

## 2. 工程修改铁律
- **前后端契约对齐**：修改后端 Pydantic 请求/响应字段时，必须同步更新 `frontend/src/types.ts`。
- **增量开发原则**：每次只聚焦完成一个明确功能模块，不随意重构无关的旧代码。
