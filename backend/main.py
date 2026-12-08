import os
import socket
import urllib.request
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import db
from db import DB_DSN, ensure_schema, get_db_connection  # noqa: F401
from routers import categories_tags, feeds, interactions, resources, users


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_schema()
    yield


app = FastAPI(title="Knowledge Hub API (Standard Version)", lifespan=lifespan)

# 配置 CORS（跨域资源共享）：支持通过 CORS_ORIGINS 环境变量扩展，默认允许本地开发与容器端口
_cors_raw = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:18080")
_cors_origins = [origin.strip() for origin in _cors_raw.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    with db.get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
    return {"status": "ok"}


app.include_router(categories_tags.router)
app.include_router(users.router)
app.include_router(resources.router)
app.include_router(interactions.router)
app.include_router(feeds.router)
