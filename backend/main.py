import os
from typing import List, Optional
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import psycopg
from dotenv import load_dotenv

# 加载上一级根目录中的 .env 文件
env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

app = FastAPI(title="Knowledge Hub API (Standard Version)")

# 配置 CORS（跨域资源共享）：允许本地 Vite 前端（5173端口）访问后端接口
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_DSN = os.getenv("DATABASE_URL", "postgresql://admin:devpassword123@localhost:5432/knowledge_db")


def get_db_connection():
    return psycopg.connect(DB_DSN)


# 定义前后端请求数据模型（Pydantic 校验）
class ResourceCreateRequest(BaseModel):
    title: str
    content: str
    summary: Optional[str] = ""
    tags: List[str] = []


# 接口 1：获取文章列表（支持按关键词搜索标题、摘要或正文）
@app.get("/api/resources")
def list_resources(q: Optional[str] = None):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if q and q.strip():
                keyword = f"%{q.strip()}%"
                cur.execute(
                    """SELECT id, title, raw_content, summary, tags, created_at 
                       FROM resources 
                       WHERE title ILIKE %s OR summary ILIKE %s OR raw_content ILIKE %s
                       ORDER BY created_at DESC""",
                    (keyword, keyword, keyword)
                )
            else:
                cur.execute(
                    """SELECT id, title, raw_content, summary, tags, created_at 
                       FROM resources 
                       ORDER BY created_at DESC"""
                )
            rows = cur.fetchall()

    return [
        {
            "id": r[0],
            "title": r[1],
            "content": r[2],
            "summary": r[3] or (r[2][:100] + "..." if len(r[2]) > 100 else r[2]),
            "tags": r[4] or [],
            "created_at": r[5].strftime("%Y-%m-%d %H:%M")
        }
        for r in rows
    ]


# 接口 2：保存新文章与自定义标签到 PostgreSQL
@app.post("/api/resources")
def create_resource(req: ResourceCreateRequest):
    if not req.title.strip() or not req.content.strip():
        raise HTTPException(status_code=400, detail="标题和正文不能为空")

    final_summary = req.summary.strip() if req.summary and req.summary.strip() else (
        req.content.strip()[:100] + ("..." if len(req.content.strip()) > 100 else "")
    )
    clean_tags = [t.strip() for t in req.tags if t.strip()]

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO resources (title, raw_content, summary, tags)
                   VALUES (%s, %s, %s, %s) RETURNING id, created_at""",
                (req.title.strip(), req.content.strip(), final_summary, clean_tags)
            )
            row = cur.fetchone()
        conn.commit()

    return {
        "id": row[0],
        "title": req.title.strip(),
        "summary": final_summary,
        "tags": clean_tags,
        "created_at": row[1].strftime("%Y-%m-%d %H:%M")
    }


# 接口 3：根据 ID 删除指定文章
@app.delete("/api/resources/{resource_id}")
def delete_resource(resource_id: int):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM resources WHERE id = %s RETURNING id", (resource_id,))
            deleted = cur.fetchone()
        conn.commit()

    if not deleted:
        raise HTTPException(status_code=404, detail="未找到该文章")
    return {"message": "删除成功", "id": resource_id}
