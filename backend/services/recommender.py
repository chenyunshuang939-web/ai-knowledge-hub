import math
import re
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

from schemas import ChunkSnippet, RecommendItem, RecommendResponse, ResourceItem

_DILEMMA_STOP_PATTERN = re.compile(
    r"(如何|怎么|怎样|怎么办|为什么|什么|哪些|总是|经常|感觉|非常|还是|可以|应该|有没有|一下|一点|很多|时候|问题|方法|东西|的|了|吗|呢|啊|呀|把|被|在|和|与|我|你|他|是|有)"
)

_DILEMMA_SYNONYMS: Dict[str, List[str]] = {
    "学习": ["阅读", "记忆", "笔记", "费曼", "自学", "深度阅读"],
    "自学": ["计算机", "阅读", "笔记", "python"],
    "读书": ["阅读", "记忆", "笔记", "深度阅读"],
    "写作": ["写作", "表达", "笔记"],
    "思考": ["思维模型", "第一性原理", "逆向思维"],
    "效率": ["注意力", "深度工作", "时间表"],
    "迷茫": ["职业", "选择", "意义", "存在主义"],
    "习惯": ["习惯", "拖延", "长期主义"],
    "情绪": ["情绪", "自我关怀", "斯多葛", "佛学"],
    "打断": ["时间表", "专注", "注意力"],
    "会议": ["时间表", "管理者", "专注"],
    "吵架": ["沟通", "四骑士", "亲密关系"],
    "冷战": ["沟通", "筑墙", "四骑士"],
    "伴侣": ["亲密关系", "伴侣", "沟通"],
    "睡不好": ["睡眠", "节律"],
    "熬夜": ["睡眠", "精力"],
    "精力": ["精力", "睡眠"],
    "理财": ["金钱", "财富", "投资"],
    "投资": ["金钱", "财富", "投资", "复利"],
    "看书": ["阅读", "记忆", "笔记"],
    "读完": ["阅读", "记忆", "笔记"],
    "记不住": ["记忆", "间隔重复", "笔记"],
    "讲不出": ["费曼", "记忆", "笔记"],
    "忘": ["记忆", "间隔重复", "笔记"],
    "记忆": ["记忆", "间隔重复"],
    "线代": ["线性代数", "矩阵", "向量"],
    "矩阵": ["线性代数", "矩阵"],
    "微积分": ["微积分", "数学分析", "导数"],
    "导数": ["微积分", "数学分析"],
    "职场": ["职业", "工作"],
    "毕业": ["职业", "专业"],
    "短视频": ["数字极简", "手机", "注意力"],
    "戒断": ["数字极简", "注意力"],
    "手机": ["数字极简", "专注"],
    "分心": ["注意力", "专注", "数字极简"],
    "专注": ["注意力", "深度工作", "时间表"],
    "贝叶斯": ["贝叶斯", "概率"],
    "拖延": ["拖延", "两分钟", "行动"],
    "不敢开始": ["拖延", "两分钟", "行动"],
    "害怕出错": ["拖延", "行动", "情绪"],
    "阳明": ["阳明", "传习录", "知行合一"],
    "知行": ["阳明", "传习录", "知行合一"],
    "佛学": ["佛学", "佛教", "金刚经"],
    "执念": ["佛学", "执念", "金刚经"],
    "内耗": ["情绪", "冥想", "佛学", "阳明"],
    "焦虑": ["情绪", "睡眠", "注意力", "自我关怀"],
    "生态": ["生态", "气候", "能源", "地理", "行星边界"],
    "气候": ["气候", "能源", "生态", "行星边界"],
    "地理": ["地理", "枪炮", "生态", "演化"],
    "制度": ["制度", "法治", "权力制衡", "契约", "国家为什么会失败"],
    "法律": ["法治", "制度", "契约", "权力"],
    "审美": ["审美", "美学", "艺术", "音乐", "建筑"],
    "艺术": ["审美", "美学", "艺术", "音乐", "建筑"],
    "音乐": ["音乐", "审美", "艺术", "情感"],
    "建筑": ["建筑", "空间", "审美", "美学"],
    "演化": ["演化", "进化", "基因", "自然选择"],
    "算法": ["人工智能", "大语言模型", "信息论", "数字文明"],
    "原则": ["原则", "决策", "使命", "价值观"],
    "化学": ["化学", "元素周期律", "分子", "化学键", "材料"],
    "分子": ["化学", "分子", "化学键", "热力学"],
    "地缘": ["地缘政治", "大国", "海权", "国际博弈", "贸易"],
    "国际": ["地缘政治", "大国", "国际贸易", "全球化"],
    "书法": ["书法", "线条", "笔势", "审美", "艺术"],
    "反脆弱": ["反脆弱", "黑天鹅", "不对称风险", "概率"],
    "黑天鹅": ["黑天鹅", "反脆弱", "风险", "概率"],
    "资产配置": ["资产配置", "金融市场", "指数基金", "风险定价"],
    "心流": ["深度工作", "专注力", "心性"],
}


@dataclass
class ChunkRow:
    chunk_id: int
    resource_id: int
    chunk_index: int
    heading: str
    content: str
    search_text: str


def tokenize_dilemma(query: str) -> tuple[List[str], List[str], List[str]]:
    """返回 (direct_tokens, expanded_tokens, loose_chars_and_words)。"""
    clean = query.strip().lower()
    if not clean:
        return [], [], []

    direct_tokens: List[str] = []
    for eng in re.findall(r"[a-z0-9]{2,}", clean):
        direct_tokens.append(eng)

    stripped = _DILEMMA_STOP_PATTERN.sub(" ", clean)
    for span in re.findall(r"[\u4e00-\u9fff]{2,}", stripped):
        if len(span) <= 4:
            direct_tokens.append(span)
        for n in (2, 3):
            if len(span) >= n:
                for i in range(len(span) - n + 1):
                    direct_tokens.append(span[i : i + n])

    direct_tokens = list(dict.fromkeys(direct_tokens))
    expanded_tokens: List[str] = []
    for key, syns in _DILEMMA_SYNONYMS.items():
        if key in clean:
            expanded_tokens.extend(syns)
    expanded_tokens = [t for t in dict.fromkeys(expanded_tokens) if t not in direct_tokens]

    # 宽松兜底特征：单汉字/短词 + 英文词（去停用词后），保证单字如 "学" 或口语提问也能按相关性排序
    loose_units = list(
        dict.fromkeys(
            re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]", stripped)
        )
    )
    if not loose_units:
        loose_units = list(dict.fromkeys(re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]", clean)))

    return direct_tokens, expanded_tokens, loose_units


def _make_snippet(text: str, limit: int = 200) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    if len(compact) <= limit:
        return compact
    return compact[:limit].rstrip() + "..."


def _count_independent_tokens(tokens: Iterable[str]) -> int:
    """过滤互为子串的重叠 n-gram（例如 "计算机" 与 "计算" 只算一个概念）。"""
    ordered = sorted(set(tokens), key=len, reverse=True)
    independent: List[str] = []
    for tok in ordered:
        if not any(tok in existing for existing in independent):
            independent.append(tok)
    return len(independent)


def _passes_chunk_threshold(matched_tokens: set[str], bm25: float, is_short_query: bool) -> bool:
    """短问题允许单个核心词元命中强切片；长问题要求至少两个独立词元防噪。"""
    if is_short_query:
        return bm25 >= 2.2 and len(matched_tokens) >= 1
    return bm25 >= 3.6 and _count_independent_tokens(matched_tokens) >= 2


def _score_doc_signals(
    resources: List[ResourceItem],
    tags_meta: dict[str, str],
    tag_to_categories: dict[str, List[str]],
    direct_tokens: List[str],
    expanded_tokens: List[str],
    is_short_query: bool,
) -> tuple[dict[int, float], dict[int, set[str]], dict[str, float]]:
    all_tokens = direct_tokens + expanded_tokens
    doc_scores: dict[int, float] = {}
    doc_matches: dict[int, set[str]] = {}
    tag_scores: dict[str, float] = {}

    for item in resources:
        score = 0.0
        tags_info = [
            (
                t,
                t.lower(),
                tags_meta.get(t, "").lower(),
                [c.lower() for c in tag_to_categories.get(t, [])],
            )
            for t in item.tags
        ]
        title_l = item.title.lower()
        summary_l = item.summary.lower()
        content_l = item.content.lower()

        matched: set[str] = set()
        raw_matched: set[str] = set()
        strong_hits = 0
        for tok in all_tokens:
            weight_scale = 1.0 if tok in direct_tokens else 0.75
            hit_strong = False
            for tag_orig, tag_l, tag_desc_l, cat_names_l in tags_info:
                if tok in tag_l:
                    score += 6.0 * weight_scale
                    tag_scores[tag_orig] = tag_scores.get(tag_orig, 0.0) + 6.0 * weight_scale
                    matched.add(f"#{tag_orig}")
                    raw_matched.add(tok)
                    hit_strong = True
                elif any(tok in cn for cn in cat_names_l):
                    score += 3.2 * weight_scale
                    tag_scores[tag_orig] = tag_scores.get(tag_orig, 0.0) + 3.2 * weight_scale
                    matched.add(f"大类:{tok}")
                    raw_matched.add(tok)
                    hit_strong = True
                elif tag_desc_l and tok in tag_desc_l:
                    score += 2.5 * weight_scale
                    tag_scores[tag_orig] = tag_scores.get(tag_orig, 0.0) + 2.5 * weight_scale
                    raw_matched.add(tok)
                    hit_strong = True
            if tok in title_l:
                score += 4.0 * weight_scale
                matched.add(tok)
                raw_matched.add(tok)
                hit_strong = True
            if tok in summary_l:
                score += 2.5 * weight_scale
                matched.add(tok)
                raw_matched.add(tok)
                hit_strong = True
            if hit_strong:
                strong_hits += 1
            elif tok in content_l:
                score += 1.0 * weight_scale
                matched.add(tok)
                raw_matched.add(tok)

        independent_count = _count_independent_tokens(raw_matched)
        min_strong_score = 2.5 if is_short_query else 6.0
        if score > 0 and (
            independent_count >= 2
            or (strong_hits >= 1 and score >= min_strong_score)
        ):
            if item.avg_score:
                score += 0.15 * item.avg_score
            doc_scores[item.id] = score
            doc_matches[item.id] = matched

    return doc_scores, doc_matches, tag_scores


def _score_chunks_bm25(
    chunks: List[ChunkRow],
    direct_tokens: List[str],
    expanded_tokens: List[str],
    is_short_query: bool,
) -> tuple[dict[int, float], dict[int, List[ChunkSnippet]], dict[int, set[str]]]:
    """对切片 pool 运行长度归一化 BM25 打分，并提取每篇文章的最佳命中切片。"""
    if not chunks:
        return {}, {}, {}

    all_tokens = direct_tokens + expanded_tokens
    n_chunks = len(chunks)
    doc_freqs: dict[str, int] = {tok: 0 for tok in all_tokens}
    lowered_chunks: List[Tuple[ChunkRow, str, str, int]] = []
    total_len = 0

    for row in chunks:
        st_l = row.search_text.lower()
        hd_l = row.heading.lower()
        length = max(40, len(re.sub(r"\s+", "", row.content)))
        total_len += length
        lowered_chunks.append((row, st_l, hd_l, length))
        for tok in all_tokens:
            if tok in st_l:
                doc_freqs[tok] += 1

    avg_len = total_len / n_chunks if n_chunks else 200.0
    k1 = 1.2
    b = 0.65

    best_resource_score: dict[int, float] = {}
    resource_matched_tokens: dict[int, set[str]] = {}
    per_resource_chunks: dict[int, List[Tuple[float, ChunkSnippet]]] = {}

    for row, st_l, hd_l, length in lowered_chunks:
        bm25 = 0.0
        chunk_tokens: set[str] = set()
        for tok in all_tokens:
            df = doc_freqs[tok]
            if df == 0:
                continue
            tf = st_l.count(tok)
            if tf <= 0:
                continue
            idf = math.log(1.0 + (n_chunks - df + 0.5) / (df + 0.5))
            norm_tf = (tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * (length / avg_len)))
            scale = 1.0 if tok in direct_tokens else 0.72
            heading_bonus = 1.35 if tok in hd_l else 1.0
            bm25 += idf * norm_tf * scale * heading_bonus
            chunk_tokens.add(tok)

        if _passes_chunk_threshold(chunk_tokens, bm25, is_short_query):
            rid = row.resource_id
            if bm25 > best_resource_score.get(rid, 0.0):
                best_resource_score[rid] = bm25
            resource_matched_tokens.setdefault(rid, set()).update(chunk_tokens)
            per_resource_chunks.setdefault(rid, []).append(
                (
                    bm25,
                    ChunkSnippet(
                        chunk_id=row.chunk_id,
                        chunk_index=row.chunk_index,
                        heading=row.heading,
                        snippet=_make_snippet(row.content),
                    ),
                )
            )

    top_chunks_by_res: dict[int, List[ChunkSnippet]] = {}
    for rid, scored_list in per_resource_chunks.items():
        scored_list.sort(key=lambda pair: pair[0], reverse=True)
        top_chunks_by_res[rid] = [snip for _, snip in scored_list[:2]]

    return best_resource_score, top_chunks_by_res, resource_matched_tokens


def _score_loose_relevance(
    resources: List[ResourceItem],
    chunks: List[ChunkRow],
    tags_meta: dict[str, str],
    tag_to_categories: dict[str, List[str]],
    loose_units: List[str],
    limit: int,
) -> tuple[List[RecommendItem], List[str]]:
    """兜底宽松相关性排序：当高精度词汇未命中时，基于单字/短词/大类重叠给出相关度排序结果。"""
    if not loose_units or not resources:
        return [], []

    chunks_by_res: dict[int, List[ChunkRow]] = {}
    for ch in chunks:
        chunks_by_res.setdefault(ch.resource_id, []).append(ch)

    scored: List[RecommendItem] = []
    tag_scores: dict[str, float] = {}

    for item in resources:
        score = 0.0
        matched_units: List[str] = []
        tags_text = " ".join(
            f"{t} {tags_meta.get(t, '')} {' '.join(tag_to_categories.get(t, []))}" for t in item.tags
        ).lower()
        title_l = item.title.lower()
        summary_l = item.summary.lower()
        body_l = item.content.lower()

        for unit in loose_units:
            hit = False
            if unit in tags_text:
                score += 2.2
                hit = True
                for t in item.tags:
                    if unit in t.lower() or any(unit in c.lower() for c in tag_to_categories.get(t, [])):
                        tag_scores[t] = tag_scores.get(t, 0.0) + 2.2
            if unit in title_l:
                score += 1.8
                hit = True
            if unit in summary_l:
                score += 1.0
                hit = True
            if not hit and unit in body_l:
                score += 0.4
                hit = True
            if hit:
                matched_units.append(unit)

        if score <= 0:
            continue

        # 过滤完全随机 1 个孤立低权字的纯偶然碰撞；若输入本身仅 1 字且命中标题/标签则放行
        is_single_unit_query = len(loose_units) <= 1
        if (not is_single_unit_query and len(matched_units) < 2 and score < 2.2) or (
            is_single_unit_query and score < 1.5
        ):
            continue

        if item.avg_score:
            score += 0.1 * item.avg_score

        res_chunks = chunks_by_res.get(item.id, [])
        best_snippets: List[ChunkSnippet] = []
        if res_chunks:
            best_ch = max(
                res_chunks,
                key=lambda ch: sum(1 for u in loose_units if u in ch.search_text.lower()),
            )
            best_snippets = [
                ChunkSnippet(
                    chunk_id=best_ch.chunk_id,
                    chunk_index=best_ch.chunk_index,
                    heading=best_ch.heading,
                    snippet=_make_snippet(best_ch.content),
                )
            ]

        scored.append(
            RecommendItem(
                resource=item,
                score=round(score, 2),
                match_reasons=[f"弱相关特征：{', '.join(matched_units[:5])}"],
                matched_chunks=best_snippets,
            )
        )

    scored.sort(
        key=lambda x: (x.score, x.resource.avg_score or 0.0, x.resource.rating_count),
        reverse=True,
    )
    rec_tags = [name for name, _ in sorted(tag_scores.items(), key=lambda kv: kv[1], reverse=True)[:3]]
    return scored[:limit], rec_tags


def score_and_recommend(
    clean_q: str,
    resources: List[ResourceItem],
    tags_meta: dict[str, str],
    chunks: Optional[List[ChunkRow]] = None,
    tag_to_categories: Optional[dict[str, List[str]]] = None,
    mode: str = "hybrid",
    limit: int = 5,
) -> RecommendResponse:
    direct_tokens, expanded_tokens, loose_units = tokenize_dilemma(clean_q)
    if not direct_tokens and not expanded_tokens and not loose_units:
        return RecommendResponse(
            query=clean_q,
            recommended_tags=[],
            items=[],
            retrieval_mode=mode,
            low_confidence=False,
            notice="",
            refused=True,
            refusal_message="请补充有效的中文或英文关键词。",
        )

    cat_map = tag_to_categories or {}
    is_short_query = _count_independent_tokens(direct_tokens) <= 1
    doc_scores, doc_matches, tag_scores = _score_doc_signals(
        resources, tags_meta, cat_map, direct_tokens, expanded_tokens, is_short_query
    )
    chunk_scores: dict[int, float] = {}
    top_chunks_by_res: dict[int, List[ChunkSnippet]] = {}
    chunk_matches: dict[int, set[str]] = {}

    if mode != "doc_only" and chunks:
        chunk_scores, top_chunks_by_res, chunk_matches = _score_chunks_bm25(
            chunks, direct_tokens, expanded_tokens, is_short_query
        )

    resource_by_id = {item.id: item for item in resources}
    doc_ranked = sorted(doc_scores.keys(), key=lambda rid: doc_scores[rid], reverse=True)
    chunk_ranked = sorted(chunk_scores.keys(), key=lambda rid: chunk_scores[rid], reverse=True)
    doc_rank_map = {rid: idx + 1 for idx, rid in enumerate(doc_ranked)}
    chunk_rank_map = {rid: idx + 1 for idx, rid in enumerate(chunk_ranked)}

    candidate_ids = set(doc_scores.keys()) | set(chunk_scores.keys())
    scored_items: List[RecommendItem] = []

    for rid in candidate_ids:
        item = resource_by_id.get(rid)
        if not item:
            continue

        d_score = doc_scores.get(rid, 0.0)
        c_score = chunk_scores.get(rid, 0.0)

        if mode == "doc_only":
            final_score = d_score
        else:
            rrf_doc = (1.0 / (15 + doc_rank_map[rid])) if rid in doc_rank_map else 0.0
            rrf_chunk = (1.25 / (15 + chunk_rank_map[rid])) if rid in chunk_rank_map else 0.0
            quality_bonus = 0.002 * (item.avg_score or 0.0)
            final_score = round((rrf_doc + rrf_chunk + quality_bonus) * 100.0 + 0.15 * d_score + 0.35 * c_score, 2)

        merged_tokens = sorted(doc_matches.get(rid, set()) | chunk_matches.get(rid, set()))[:5]
        matched_chunks = top_chunks_by_res.get(rid, [])
        reasons: List[str] = []
        if merged_tokens:
            reasons.append(f"匹配：{', '.join(merged_tokens)}")
        if matched_chunks:
            reasons.append(f"命中段落：{matched_chunks[0].heading}")

        scored_items.append(
            RecommendItem(
                resource=item,
                score=round(final_score, 2),
                match_reasons=reasons,
                matched_chunks=matched_chunks,
            )
        )

    scored_items.sort(
        key=lambda x: (x.score, x.resource.avg_score or 0.0, x.resource.rating_count),
        reverse=True,
    )
    recommended_tags = [
        name for name, _ in sorted(tag_scores.items(), key=lambda kv: kv[1], reverse=True)[:3]
    ]
    safe_limit = max(1, min(limit, 20))
    top_items = scored_items[:safe_limit]

    if top_items:
        return RecommendResponse(
            query=clean_q,
            recommended_tags=recommended_tags,
            items=top_items,
            retrieval_mode="hybrid_chunk_rrf" if mode != "doc_only" else "doc_only",
            low_confidence=False,
            notice="",
            refused=False,
            refusal_message="",
        )

    # Tier 3 宽松相关性兜底：只要输入存在相关特征，就不直接返回空，而是按相关度排序并提示“延伸相关”
    loose_items, loose_tags = _score_loose_relevance(
        resources, chunks or [], tags_meta, cat_map, loose_units, safe_limit
    )
    if loose_items:
        return RecommendResponse(
            query=clean_q,
            recommended_tags=loose_tags,
            items=loose_items,
            retrieval_mode="loose_relevance_fallback",
            low_confidence=True,
            notice="未找到高精度精确匹配，以下按相关度由高到低展示可能相关的延伸内容：",
            refused=False,
            refusal_message="",
        )

    return RecommendResponse(
        query=clean_q,
        recommended_tags=[],
        items=[],
        retrieval_mode="hybrid_chunk_rrf" if mode != "doc_only" else "doc_only",
        low_confidence=True,
        notice="",
        refused=True,
        refusal_message="站内已核验知识库暂无与该输入任何字面或主题相关的已发布内容。",
    )
