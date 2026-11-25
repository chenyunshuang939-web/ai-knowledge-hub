import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException

from schemas import (
    RagActionItem,
    RagAskResponse,
    RagCitation,
    RagStatusResponse,
    ResourceItem,
)
from services.recommender import ChunkRow, score_and_recommend


def get_rag_config() -> Tuple[str, str, str]:
    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    base_url = (os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip() or "https://api.deepseek.com").rstrip("/")
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-flash").strip() or "deepseek-flash"
    return api_key, base_url, model


def get_rag_status() -> RagStatusResponse:
    api_key, base_url, model = get_rag_config()
    return RagStatusResponse(
        configured=bool(api_key and api_key != "your_deepseek_api_key_here"),
        model=model,
        base_url=base_url,
    )


def call_deepseek_json(
    system_prompt: str,
    user_prompt: str,
    api_key: str,
    base_url: str,
    model: str,
) -> dict:
    endpoint = f"{base_url}/chat/completions"
    body_obj = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 1500,
        "response_format": {"type": "json_object"},
    }
    if "flash" in model.lower():
        # 关闭推理链以降低输出 token 计费与响应耗时，并避免思考 token 挤占 JSON 长度
        body_obj["thinking"] = {"type": "disabled"}
    payload = json.dumps(body_obj, ensure_ascii=False).encode("utf-8")

    request = urllib.request.Request(
        endpoint,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")[:200]
        except Exception:
            pass
        if exc.code in (401, 403):
            raise HTTPException(status_code=502, detail="DeepSeek API 密钥无效或无权限，请检查 .env 中的 DEEPSEEK_API_KEY")
        raise HTTPException(status_code=502, detail=f"DeepSeek 接口请求失败（HTTP {exc.code}）{': ' + err_body if err_body else ''}")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HTTPException(status_code=502, detail=f"连接 DeepSeek 接口超时或网络不可达：{exc}")

    try:
        outer = json.loads(raw)
        content = outer["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=502, detail="DeepSeek 返回结构异常，无法解析生成结果")

    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        raise HTTPException(status_code=502, detail="DeepSeek 未返回合法 JSON 格式")


def _build_evidence_context(
    rec_items,
    chunk_by_id: Dict[int, ChunkRow],
) -> Tuple[List[RagCitation], str]:
    citations: List[RagCitation] = []
    blocks: List[str] = []

    for idx, entry in enumerate(rec_items, start=1):
        res = entry.resource
        top_chunk = entry.matched_chunks[0] if entry.matched_chunks else None
        full_chunk = chunk_by_id.get(top_chunk.chunk_id) if top_chunk else None

        heading = top_chunk.heading if top_chunk else "内容摘要"
        quote_source = full_chunk.content if full_chunk else (res.content[:600] if res.content else res.summary)
        quote_excerpt = (top_chunk.snippet if top_chunk else res.summary).strip()

        citations.append(
            RagCitation(
                citation_index=idx,
                resource_id=res.id,
                title=res.title,
                author=res.author,
                source_url=res.source_url,
                display_mode=res.display_mode,
                chunk_id=top_chunk.chunk_id if top_chunk else None,
                heading=heading,
                quote=quote_excerpt,
            )
        )

        blocks.append(
            f"[{idx}] 标题：{res.title}\n"
            f"标签：{', '.join(res.tags)}\n"
            f"导读：{res.summary}\n"
            f"命中章节（{heading}）：\n{quote_source[:800]}"
        )

    return citations, "\n\n---\n\n".join(blocks)


def ask_rag_grounded(
    clean_q: str,
    resources: List[ResourceItem],
    tags_meta: dict[str, str],
    chunks: List[ChunkRow],
    tag_to_categories: Optional[dict[str, List[str]]] = None,
    top_k: int = 5,
) -> RagAskResponse:
    started = time.perf_counter()
    safe_top_k = max(1, min(top_k, 8))
    rec = score_and_recommend(
        clean_q,
        resources,
        tags_meta,
        chunks=chunks,
        tag_to_categories=tag_to_categories,
        mode="hybrid",
        limit=safe_top_k,
    )

    api_key, base_url, model = get_rag_config()
    if rec.refused or not rec.items:
        return RagAskResponse(
            query=clean_q,
            refused=True,
            refusal_reason=rec.refusal_message,
            recommended_tags=rec.recommended_tags,
            model=model,
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    if not api_key or api_key == "your_deepseek_api_key_here":
        if rec.low_confidence:
            return RagAskResponse(
                query=clean_q,
                refused=True,
                refusal_reason="仅检索到弱相关内容且未配置 DeepSeek API 进行语义核验，已自动拦截。",
                recommended_tags=rec.recommended_tags,
                model=model,
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        raise HTTPException(
            status_code=503,
            detail="尚未配置 DEEPSEEK_API_KEY，请在 .env 中填入有效密钥后重试",
        )

    chunk_by_id = {c.chunk_id: c for c in chunks}
    citations, evidence_text = _build_evidence_context(rec.items, chunk_by_id)

    system_prompt = (
        "你是「知识精选」站内 RAG 助手，必须严格遵守以下事实性与引用铁律：\n"
        "1. 只能依据下面提供的编号资料 [1]..[N] 回答，严禁编造资料中未出现的方法、书名、作者或数据。\n"
        "2. 必须先做语义相关性核验：如果用户问题属于站外具体领域（如股票/期货明日预测、医疗诊断、汽车维修、游戏攻略、实时票价等），"
        "而提供的资料只是泛哲学或无关领域（哪怕词面上碰巧出现‘价格’‘预测’等字眼），必须诚实拒答：设置 refused=true 并写明 refusal_reason。\n"
        "3. 当资料确实支撑回答时，设置 refused=false，输出简明 summary（1-2句话，含 [1] 编号）以及 2-4 条可执行 action_items，"
        "每条 action_item 必须给出有效的 citation_indices 数组（只能取自 [1..N]）。\n"
        "4. 必须严格输出合法 JSON 对象，字段如下：\n"
        '{"refused": boolean, "refusal_reason": string, "summary": string, '
        '"action_items": [{"title": string, "detail": string, "citation_indices": [int]}]}'
    )
    user_prompt = f"用户困惑/问题：{clean_q}\n\n站内已核验检索资料：\n{evidence_text}"

    llm_data = call_deepseek_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        api_key=api_key,
        base_url=base_url,
        model=model,
    )

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    if bool(llm_data.get("refused")):
        return RagAskResponse(
            query=clean_q,
            refused=True,
            refusal_reason=str(llm_data.get("refusal_reason") or "站内已核验资料未能覆盖该具体问题，已触发语义拒答保护。"),
            recommended_tags=rec.recommended_tags,
            model=model,
            latency_ms=elapsed_ms,
        )

    max_idx = len(citations)
    valid_actions: List[RagActionItem] = []
    used_indices: set[int] = set()
    raw_actions = llm_data.get("action_items") or []
    if isinstance(raw_actions, list):
        for raw_item in raw_actions[:5]:
            if not isinstance(raw_item, dict):
                continue
            title = str(raw_item.get("title") or "").strip()
            detail = str(raw_item.get("detail") or "").strip()
            raw_cites = raw_item.get("citation_indices") or []
            clean_cites = [
                int(idx)
                for idx in raw_cites
                if isinstance(idx, (int, float)) and 1 <= int(idx) <= max_idx
            ]
            clean_cites = list(dict.fromkeys(clean_cites))
            if title and detail and clean_cites:
                valid_actions.append(
                    RagActionItem(title=title, detail=detail, citation_indices=clean_cites)
                )
                used_indices.update(clean_cites)

    summary_text = str(llm_data.get("summary") or "").strip()
    for m in re.findall(r"\[(\d+)\]", summary_text):
        num = int(m)
        if 1 <= num <= max_idx:
            used_indices.add(num)

    # 后置防幻觉拦截：如果没有任何一条带有效站内引用的行动建议，则不允许输出无依据内容
    if not valid_actions:
        return RagAskResponse(
            query=clean_q,
            refused=True,
            refusal_reason="模型生成内容未包含有效站内引用编号，系统已拦截无依据输出。",
            recommended_tags=rec.recommended_tags,
            model=model,
            latency_ms=elapsed_ms,
        )

    cited_list = [c for c in citations if c.citation_index in used_indices]
    return RagAskResponse(
        query=clean_q,
        refused=False,
        refusal_reason="",
        summary=summary_text,
        action_items=valid_actions,
        citations=cited_list,
        recommended_tags=rec.recommended_tags,
        model=model,
        latency_ms=elapsed_ms,
    )
