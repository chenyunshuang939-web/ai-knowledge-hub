import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

from services.chunker import backfill_missing_chunks

# 加载上一级根目录中的 .env 文件
env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

DB_DSN = os.getenv("DATABASE_URL", "postgresql://admin:devpassword123@localhost:5432/knowledge_db")


def get_db_dsn() -> str:
    """支持测试通过修改 main.DB_DSN 注入独立测试库连接串。"""
    main_mod = sys.modules.get("main")
    if main_mod is not None and hasattr(main_mod, "DB_DSN"):
        return getattr(main_mod, "DB_DSN")
    return DB_DSN


def get_db_connection():
    return psycopg.connect(get_db_dsn())


def ensure_schema():
    """初始化关系型表结构，并安全迁移旧的 resources.tags 字符串数组。"""
    default_categories = [
        ("物质与自然", "客观世界的底层编码与实体规律：一切不以人类主观意志为转移的客观事实、可证伪的自然规律，以及描述这些规律的纯粹形式语言。", 1),
        ("文明与社会", "人类群体的虚构秩序与博弈场：人类脱离纯粹自然界后，依靠语言、想象力与制度构建出的大规模协作网络与权力运行规则。", 2),
        ("财富与价值", "稀缺资源的分配与个人价值交换：现代社会中资源如何流动、资产如何定价，以及个体如何通过构建稀缺性参与价值交换。", 3),
        ("思维与认知", "连接外部世界与内在自我的操作系统：人脑处理信息的“软件与算法”，决定如何过滤噪音、抽象问题、规避偏见并做出高质量决策。", 4),
        ("身心与生命", "个体作为“生物—心理”精密载具的维护与升级：视角完全收束回自身，关注如何将肉体硬件与心理软件调整到最佳运行状态。", 5),
        ("精神与大道", "超越生存之上的审美体验与终极意义：在看透物理规律、社会博弈与人性弱点后，负责安顿灵魂、抵御虚无并确立生命的终极坐标。", 6),
    ]
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS resources (
                    id SERIAL PRIMARY KEY,
                    title VARCHAR(255) NOT NULL,
                    raw_content TEXT NOT NULL DEFAULT '',
                    summary TEXT,
                    author VARCHAR(100) DEFAULT '',
                    source_url TEXT DEFAULT '',
                    content_type VARCHAR(20) DEFAULT 'article',
                    display_mode VARCHAR(20) DEFAULT 'full_text',
                    review_status VARCHAR(20) DEFAULT 'published',
                    curation_source VARCHAR(30) DEFAULT 'manual',
                    tags TEXT[] DEFAULT '{}',
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                ALTER TABLE resources ADD COLUMN IF NOT EXISTS author VARCHAR(100) DEFAULT '';
                ALTER TABLE resources ADD COLUMN IF NOT EXISTS source_url TEXT DEFAULT '';
                ALTER TABLE resources ADD COLUMN IF NOT EXISTS content_type VARCHAR(20) DEFAULT 'article';
                ALTER TABLE resources ADD COLUMN IF NOT EXISTS display_mode VARCHAR(20) DEFAULT 'full_text';
                ALTER TABLE resources ADD COLUMN IF NOT EXISTS review_status VARCHAR(20) DEFAULT 'published';
                ALTER TABLE resources ADD COLUMN IF NOT EXISTS curation_source VARCHAR(30) DEFAULT 'manual';
                CREATE TABLE IF NOT EXISTS categories (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(50) UNIQUE NOT NULL,
                    description TEXT DEFAULT '',
                    sort_order INTEGER DEFAULT 0
                );
                ALTER TABLE resources
                    ADD COLUMN IF NOT EXISTS primary_category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL;
                CREATE TABLE IF NOT EXISTS tags (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(50) UNIQUE NOT NULL,
                    description TEXT DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS category_tags (
                    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
                    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
                    PRIMARY KEY (category_id, tag_id)
                );
                CREATE TABLE IF NOT EXISTS resource_tags (
                    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
                    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
                    PRIMARY KEY (resource_id, tag_id)
                );
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    display_name VARCHAR(50) NOT NULL DEFAULT '',
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS ratings (
                    id SERIAL PRIMARY KEY,
                    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    score INTEGER NOT NULL CHECK (score BETWEEN 1 AND 5),
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (resource_id, user_id)
                );
                CREATE TABLE IF NOT EXISTS comments (
                    id SERIAL PRIMARY KEY,
                    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS user_bookmarks (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
                    status VARCHAR(20) NOT NULL DEFAULT 'to_read' CHECK (status IN ('to_read', 'done')),
                    note TEXT NOT NULL DEFAULT '',
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (user_id, resource_id)
                );
                CREATE TABLE IF NOT EXISTS resource_chunks (
                    id SERIAL PRIMARY KEY,
                    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
                    chunk_index INTEGER NOT NULL,
                    heading VARCHAR(255) NOT NULL DEFAULT '',
                    content TEXT NOT NULL,
                    search_text TEXT NOT NULL,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (resource_id, chunk_index)
                );
                ALTER TABLE resource_chunks ADD COLUMN IF NOT EXISTS chunk_index INTEGER NOT NULL DEFAULT 0;
                ALTER TABLE resource_chunks ADD COLUMN IF NOT EXISTS heading VARCHAR(255) NOT NULL DEFAULT '';
                ALTER TABLE resource_chunks ADD COLUMN IF NOT EXISTS content TEXT NOT NULL DEFAULT '';
                ALTER TABLE resource_chunks ADD COLUMN IF NOT EXISTS search_text TEXT NOT NULL DEFAULT '';
                ALTER TABLE resource_chunks ADD COLUMN IF NOT EXISTS created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP;
                DO $$
                BEGIN
                    ALTER TABLE resource_chunks ALTER COLUMN chunk_text DROP NOT NULL;
                EXCEPTION WHEN undefined_column THEN
                    NULL;
                END $$;
                CREATE UNIQUE INDEX IF NOT EXISTS uq_resource_chunks_res_idx
                    ON resource_chunks (resource_id, chunk_index);
                CREATE TABLE IF NOT EXISTS rss_sources (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    feed_url TEXT UNIQUE NOT NULL,
                    default_primary_category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
                    default_tags TEXT[] DEFAULT '{}',
                    enabled BOOLEAN NOT NULL DEFAULT TRUE,
                    last_fetched_at TIMESTAMP WITH TIME ZONE,
                    last_status VARCHAR(255) NOT NULL DEFAULT '',
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # 仅在尚无用户时初始化默认读者账号
            cur.execute("SELECT COUNT(*) FROM users")
            if cur.fetchone()[0] == 0:
                cur.execute(
                    "INSERT INTO users (username, display_name) VALUES (%s, %s) ON CONFLICT (username) DO NOTHING",
                    ("default", "默认读者"),
                )

            # 仅在尚无大类时初始化默认大类，避免覆盖用户后续自定义
            cur.execute("SELECT COUNT(*) FROM categories")
            if cur.fetchone()[0] == 0:
                cur.executemany(
                    "INSERT INTO categories (name, description, sort_order) VALUES (%s, %s, %s) ON CONFLICT (name) DO NOTHING",
                    default_categories,
                )

            # 安全迁移旧 resources.tags 数组中的标签到 tags 与 resource_tags（幂等）
            cur.execute("""
                INSERT INTO tags (name)
                SELECT DISTINCT BTRIM(t.tag)
                FROM resources r CROSS JOIN LATERAL UNNEST(r.tags) AS t(tag)
                WHERE BTRIM(t.tag) <> ''
                ON CONFLICT (name) DO NOTHING;
            """)
            cur.execute("""
                INSERT INTO resource_tags (resource_id, tag_id)
                SELECT DISTINCT r.id, tg.id
                FROM resources r
                CROSS JOIN LATERAL UNNEST(r.tags) AS t(tag)
                JOIN tags tg ON tg.name = BTRIM(t.tag)
                WHERE BTRIM(t.tag) <> ''
                ON CONFLICT DO NOTHING;
            """)
            backfill_missing_chunks(cur)
        conn.commit()
