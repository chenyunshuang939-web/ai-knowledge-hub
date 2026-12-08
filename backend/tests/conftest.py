import os
import sys
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import psycopg
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main  # noqa: E402

TEST_DSN = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql://admin:devpassword123@localhost:5432/knowledge_test_db",
)


def _ensure_test_database(dsn: str):
    parsed = urlparse(dsn)
    db_name = parsed.path.lstrip("/")
    admin_dsn = urlunparse(parsed._replace(path="/postgres"))
    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
            if not cur.fetchone():
                cur.execute(f'CREATE DATABASE "{db_name}"')


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    _ensure_test_database(TEST_DSN)
    main.DB_DSN = TEST_DSN
    with psycopg.connect(TEST_DSN) as conn:
        conn.execute(
            "DROP TABLE IF EXISTS rss_sources, resource_chunks, user_bookmarks, comments, ratings, resource_tags, category_tags, tags, categories, users, resources CASCADE"
        )
        conn.commit()
    main.ensure_schema()
    yield


@pytest.fixture(autouse=True)
def reset_data_between_tests():
    with psycopg.connect(TEST_DSN) as conn:
        conn.execute(
            "TRUNCATE TABLE rss_sources, resource_chunks, user_bookmarks, comments, ratings, resource_tags, category_tags, tags, resources RESTART IDENTITY CASCADE"
        )
        conn.execute("DELETE FROM users WHERE username <> 'default'")
        conn.execute("DELETE FROM categories WHERE id > 6")
        conn.commit()


@pytest.fixture()
def client():
    with TestClient(main.app) as test_client:
        yield test_client
