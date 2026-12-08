-- 1. 一级主域表：从世界到自我的六大认知域（每篇资源严格归属一个主域）
CREATE TABLE IF NOT EXISTS categories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) UNIQUE NOT NULL,
    description TEXT DEFAULT '',
    sort_order INTEGER DEFAULT 0
);

-- 2. 资源主表：存储文章标题、正文、介绍、来源、形式、主域与展示方式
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
    primary_category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    tags TEXT[] DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 3. 具体标签表：如 数学、注意力管理、拖延
CREATE TABLE IF NOT EXISTS tags (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) UNIQUE NOT NULL,
    description TEXT DEFAULT ''
);

-- 4. 大类与标签的多对多关联表（支持一个小类标签分属于多个大类）
CREATE TABLE IF NOT EXISTS category_tags (
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (category_id, tag_id)
);

-- 5. 内容与标签的多对多关联表
CREATE TABLE IF NOT EXISTS resource_tags (
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (resource_id, tag_id)
);

-- 6. 用户表：为“我的评分”提供可靠归属
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    display_name VARCHAR(50) NOT NULL DEFAULT '',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 7. 评分表：同一用户对同一内容仅保留一条 1-5 整数评分记录
CREATE TABLE IF NOT EXISTS ratings (
    id SERIAL PRIMARY KEY,
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    score INTEGER NOT NULL CHECK (score BETWEEN 1 AND 5),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (resource_id, user_id)
);

-- 8. 评论表：记录读者针对具体内容的思考、讨论与感悟
CREATE TABLE IF NOT EXISTS comments (
    id SERIAL PRIMARY KEY,
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 9. 个人收藏与实践闭环表：想看 (to_read) / 已读已实践 (done) + 个人实践笔记
CREATE TABLE IF NOT EXISTS user_bookmarks (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    status VARCHAR(20) NOT NULL DEFAULT 'to_read' CHECK (status IN ('to_read', 'done')),
    note TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, resource_id)
);

-- 10. 内容切片表：为 Phase 2 段落级检索与引用溯源提供结构化上下文切片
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

-- 11. 优质 RSS / Atom 订阅源表：支持定期或一键拉取最新全文进入待核验队列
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
