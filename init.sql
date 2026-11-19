-- 1. 启用 pgvector 向量扩展
CREATE EXTENSION IF NOT EXISTS vector;

-- 2. 资源主表：存储文章标题、正文、AI生成的摘要与标签
CREATE TABLE IF NOT EXISTS resources (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    raw_content TEXT NOT NULL,
    summary TEXT,
    tags TEXT[] DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 3. 向量块子表：存储切分后的段落文本及对应的 1024 维浮点数向量
CREATE TABLE IF NOT EXISTS resource_chunks (
    id SERIAL PRIMARY KEY,
    resource_id INTEGER REFERENCES resources(id) ON DELETE CASCADE,
    chunk_text TEXT NOT NULL,
    embedding VECTOR(1024)
);

-- 4. 创建 HNSW 余弦相似度检索索引，加速向量搜索
CREATE INDEX IF NOT EXISTS idx_chunks_embedding 
ON resource_chunks USING hnsw (embedding vector_cosine_ops);
