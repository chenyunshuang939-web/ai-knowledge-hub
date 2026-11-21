# 项目开发规范 (AGENTS.md)

## 1. 技术栈锁定
- **前端**：React + TypeScript (位于 `frontend/` 目录，端口 `5173`)，保持轻量内联样式或基础 CSS，禁止引入重型 UI 组件库。
- **后端**：Python + FastAPI + Psycopg3 (位于 `backend/` 目录，端口 `8000`)。
- **数据库**：PostgreSQL 16 (运行于 Docker 容器 `ai_hub_postgres`，端口 `5432`)。
- **范围限制**：当前阶段**严禁接入任何外部大模型 API 或向量检索依赖**，专注纯关系型数据库与核心交互体验。

## 2. 工程修改铁律
- **前后端契约对齐**：修改后端 Pydantic 请求/响应字段时，必须同步更新 `frontend/src/types.ts`。
- **增量开发原则**：每次只聚焦完成一个明确功能模块，不随意重构无关的旧代码。
