import re
from typing import List

from schemas import RecommendItem, RecommendResponse, ResourceItem

_DILEMMA_STOP_PATTERN = re.compile(
    r"(如何|怎么|怎样|怎么办|为什么|什么|哪些|总是|经常|感觉|非常|还是|可以|应该|的|了|吗|呢|啊|呀|把|被|在|和|与|我|你|他|是|有)"
)

_DILEMMA_SYNONYMS = {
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
    "贝叶斯": ["贝叶斯", "概率"],
    "拖延": ["拖延", "两分钟", "行动"],
    "阳明": ["阳明", "传习录", "知行合一"],
    "佛学": ["佛学", "佛教", "金刚经"],
    "执念": ["佛学", "执念", "金刚经"],
}


def tokenize_dilemma(query: str) -> tuple[List[str], List[str]]:
    clean = query.strip().lower()
    if not clean:
        return [], []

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
    return direct_tokens, expanded_tokens


def score_and_recommend(
    clean_q: str,
    resources: List[ResourceItem],
    tags_meta: dict[str, str],
    limit: int = 5,
) -> RecommendResponse:
    direct_tokens, expanded_tokens = tokenize_dilemma(clean_q)
    all_tokens = direct_tokens + expanded_tokens
    if not all_tokens:
        return RecommendResponse(query=clean_q, recommended_tags=[], items=[])

    scored_items: List[RecommendItem] = []
    tag_scores: dict[str, float] = {}

    for item in resources:
        score = 0.0
        tags_lower = [(t, t.lower(), tags_meta.get(t, "").lower()) for t in item.tags]
        title_l = item.title.lower()
        summary_l = item.summary.lower()
        content_l = item.content.lower()

        matched_tokens = set()
        for tok in all_tokens:
            weight_scale = 1.0 if tok in direct_tokens else 0.75
            hit_here = False
            for tag_orig, tag_l, tag_desc_l in tags_lower:
                if tok in tag_l:
                    score += 6.0 * weight_scale
                    tag_scores[tag_orig] = tag_scores.get(tag_orig, 0.0) + 6.0 * weight_scale
                    matched_tokens.add(f"#{tag_orig}")
                    hit_here = True
                elif tag_desc_l and tok in tag_desc_l:
                    score += 2.5 * weight_scale
                    tag_scores[tag_orig] = tag_scores.get(tag_orig, 0.0) + 2.5 * weight_scale
                    hit_here = True
            if tok in title_l:
                score += 4.0 * weight_scale
                matched_tokens.add(tok)
                hit_here = True
            if tok in summary_l:
                score += 2.5 * weight_scale
                matched_tokens.add(tok)
                hit_here = True
            if tok in content_l:
                score += 1.2 * weight_scale
                if not hit_here:
                    matched_tokens.add(tok)

        if score > 0:
            if item.avg_score:
                score += 0.15 * item.avg_score
            reasons = [f"匹配：{', '.join(sorted(matched_tokens)[:5])}"]
            scored_items.append(
                RecommendItem(resource=item, score=round(score, 2), match_reasons=reasons)
            )

    scored_items.sort(
        key=lambda x: (x.score, x.resource.avg_score or 0.0, x.resource.rating_count),
        reverse=True,
    )
    recommended_tags = [
        name for name, _ in sorted(tag_scores.items(), key=lambda kv: kv[1], reverse=True)[:3]
    ]
    safe_limit = max(1, min(limit, 20))
    return RecommendResponse(
        query=clean_q,
        recommended_tags=recommended_tags,
        items=scored_items[:safe_limit],
    )
