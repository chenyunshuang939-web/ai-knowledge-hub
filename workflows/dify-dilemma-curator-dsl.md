# Dify 外部编排方案：困境推荐助手 & 待核验内容采集流

> **核心工程边界**：所有外部 AI / Workflow 自动化生成的条目，只能写入 `review_status = "pending_review"`，必须经过人类在前端「待核验队列」审阅点击「核验发布」后，才会出现在公开精选列表、分类统计与推荐结果中。

---

## 方案 A：Dify Workflow —— 网页精读采集入待核验队列

### 节点编排

1. **开始节点（Start）**：输入 `target_url`（String）、`user_note`（String，可选）
2. **HTTP 请求节点 1（抓取元信息与正文）**
   - Method: `POST`
   - URL: `http://host.docker.internal:8000/api/metadata/fetch`
   - Body (JSON):
     ```json
     {
       "url": "{{target_url}}"
     }
     ```
3. **LLM 节点（仅在外部 Dify 中使用，输出结构化 JSON，禁止直接入正式库）**
   - System Prompt 模板：
     ```text
     你是一名严谨的知识库编辑。请根据抓取到的网页标题、描述与正文片段，输出严格 JSON：
     {
       "title": "精炼中文标题（保留核心专有名词）",
       "summary": "2-3 句话推荐理由，说明它解决了什么具体困境（不超过 150 字）",
       "tags": ["2到4个高信噪比短标签，如 时间表、注意力、沟通"],
       "display_mode": "如果提取正文足够完整且非视频站则填 full_text，否则填 link_only"
     }
     严禁编造原文中不存在的结论或实验数据。
     ```
4. **HTTP 请求节点 2（写入待核验队列）**
   - Method: `POST`
   - URL: `http://host.docker.internal:8000/api/resources`
   - Body (JSON):
     ```json
     {
       "title": "{{llm_title}}",
       "summary": "{{llm_summary}}",
       "author": "{{meta_author}}",
       "source_url": "{{target_url}}",
       "content_type": "article",
       "display_mode": "{{llm_display_mode}}",
       "content": "{{meta_content}}",
       "tags": "{{llm_tags}}",
       "review_status": "pending_review",
       "curation_source": "ai_draft",
       "verify_url": true
     }
     ```

---

## 方案 B：Dify Custom Tool（OpenAPI）—— 站内困境匹配与检索

可在 Dify「工具 → 自定义工具」直接导入以下 OpenAPI Schema，让 Agent 调用本系统本地接口做工具增强（Grounding），而非凭空幻觉推荐：

```yaml
openapi: 3.1.0
info:
  title: AI Knowledge Hub Local Tools
  version: 1.0.0
servers:
  - url: http://host.docker.internal:8000
paths:
  /api/recommend:
    get:
      operationId: recommendByDilemma
      summary: 根据用户当前困境描述匹配站内已人工核验的高分内容与推荐标签
      parameters:
        - name: q
          in: query
          required: true
          schema:
            type: string
          description: 用户困境描述，例如：白天老是被会议打断写不了代码怎么办
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            default: 5
      responses:
        "200":
          description: 匹配结果与推荐理由
  /api/metadata/fetch:
    post:
      operationId: fetchVerifiedMetadata
      summary: 在服务端校验 URL 可达性（含 SSRF 与软 404 防护）并抽取网页正文
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [url]
              properties:
                url:
                  type: string
      responses:
        "200":
          description: 校验后的标题、作者、描述与清洗正文
```
