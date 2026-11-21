from typing import List

from fastapi import APIRouter, HTTPException

from db import get_db_connection
from schemas import UserCreateRequest, UserItem

router = APIRouter()


@router.get("/api/users", response_model=List[UserItem])
def list_users():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, username, display_name FROM users ORDER BY id ASC")
            return [UserItem(id=r[0], username=r[1], display_name=r[2] or r[1]) for r in cur.fetchall()]


@router.post("/api/users", response_model=UserItem)
def create_or_get_user(req: UserCreateRequest):
    clean_name = req.username.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="用户名不能为空")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, display_name FROM users WHERE username = %s OR display_name = %s",
                (clean_name, clean_name),
            )
            existing = cur.fetchone()
            if existing:
                return UserItem(id=existing[0], username=existing[1], display_name=existing[2] or existing[1])

            cur.execute(
                "INSERT INTO users (username, display_name) VALUES (%s, %s) RETURNING id, username, display_name",
                (clean_name, clean_name),
            )
            row = cur.fetchone()
        conn.commit()
    return UserItem(id=row[0], username=row[1], display_name=row[2] or row[1])
