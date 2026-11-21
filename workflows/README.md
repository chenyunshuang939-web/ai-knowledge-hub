# 外部自动化工作流模板 (`workflows/`)

为严格遵守项目工程规范（本系统后端本身**不接入外部大模型 API 与向量检索依赖**），AI 采集摘要与工作流编排全部通过标准 HTTP API 解耦到外部 **n8n / Dify** 工作流中，并以「待核验队列 (`pending_review`)」作为质量闸门。

## 文件说明

| 文件 | 适用平台 | 用途 |
| :--- | :--- | :--- |
| `n8n-curate-to-review-queue.json` | n8n | 可直接导入的 JSON 工作流：抓取校验链接 (`/api/metadata/fetch`) -> 标准化字段 -> 写入 `pending_review` 队列 (`/api/resources`) |
| `dify-dilemma-curator-dsl.md` | Dify | Dify Workflow 编排 Prompt + OpenAPI 3.1 Custom Tool 定义（对接 `/api/recommend` 与 `/api/metadata/fetch`） |

## 质量控制边界（Human-in-the-loop）

1. **SSRF 与软 404 前置拦截**：任何通过 `/api/metadata/fetch` 或 `/api/resources` (`verify_url: true`) 提交的 URL 均经过内网 IP 屏蔽与反爬/404 内容校验。
2. **默认隔离未核验草稿**：`review_status = "pending_review"` 的内容不会出现在主站默认列表、`categories/tags` 资源计数与 `/api/recommend` 推荐结果中。
3. **人工核验发布**：审阅者在页面顶部打开「待核验队列」，检查排版正文与推荐理由后点击「核验发布」（调用 `POST /api/resources/{id}/approve`），条目才转为 `published`。

## 在 Docker 中联调提示

- 若 n8n / Dify 也运行在 Docker 容器中，请将模板中的接口地址指向 `http://host.docker.internal:8000`（后端直接暴露端口 `8000`）。
- 也可在本地先通过前端「待核验队列」与 `pytest backend/tests -v` 验证整条入库与发布链路。
