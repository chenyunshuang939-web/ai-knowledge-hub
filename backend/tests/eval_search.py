"""Phase 2 检索评测脚本：对比纯关键词 ILIKE、标签引导、文档级困境匹配、切片+文档 RRF 混合检索。

用法：
    backend\\venv\\Scripts\\python.exe backend/tests/eval_search.py
"""

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main  # noqa: E402

EVAL_FILE = BACKEND_DIR.parent / "docs" / "eval-baseline.json"


def _eval_mode(client: TestClient, cases: list[dict], mode: str) -> dict:
    pos_cases = [c for c in cases if not c.get("is_negative")]
    neg_cases = [c for c in cases if c.get("is_negative")]

    hit_at_3 = 0
    recall_at_5 = 0
    mrr_sum = 0.0
    chunk_grounded_hits = 0
    misses = []

    for case in pos_cases:
        expected = set(case["expected_titles"])
        matched_chunks_count = 0

        if mode == "keyword":
            rows = client.get("/api/resources", params={"q": case["query"], "limit": 50}).json()
            titles = [r["title"] for r in rows]
        elif mode == "tag":
            seen_ids = set()
            rows = []
            for tag in case["recommended_tags"]:
                for item in client.get("/api/resources", params={"tag": tag, "sort": "rating", "limit": 50}).json():
                    if item["id"] not in seen_ids:
                        seen_ids.add(item["id"])
                        rows.append(item)
            titles = [r["title"] for r in rows]
        elif mode == "doc_only":
            rec_data = client.get("/api/recommend", params={"q": case["query"], "mode": "doc_only", "limit": 10}).json()
            titles = [item["resource"]["title"] for item in rec_data["items"]]
        else:
            rec_data = client.get("/api/recommend", params={"q": case["query"], "mode": "hybrid", "limit": 10}).json()
            titles = [item["resource"]["title"] for item in rec_data["items"]]
            top_hit = next((it for it in rec_data["items"][:3] if it["resource"]["title"] in expected), None)
            if top_hit and len(top_hit.get("matched_chunks", [])) > 0:
                matched_chunks_count = len(top_hit["matched_chunks"])
                chunk_grounded_hits += 1

        rank = next((idx + 1 for idx, t in enumerate(titles) if t in expected), None)
        if rank is not None and rank <= 3:
            hit_at_3 += 1
        else:
            misses.append({"id": case["id"], "query": case["query"], "rank": rank, "top3": titles[:3]})
        if rank is not None and rank <= 5:
            recall_at_5 += 1
        if rank is not None:
            mrr_sum += 1.0 / rank

    refused_ok = 0
    false_positives = []
    for case in neg_cases:
        if mode in ("doc_only", "hybrid"):
            rec_data = client.get("/api/recommend", params={"q": case["query"], "mode": mode, "limit": 5}).json()
            if rec_data.get("refused") or rec_data.get("low_confidence") or len(rec_data.get("items", [])) == 0:
                refused_ok += 1
            else:
                false_positives.append(
                    {"id": case["id"], "query": case["query"], "returned": [it["resource"]["title"] for it in rec_data["items"]]}
                )

    n_pos = len(pos_cases) or 1
    n_neg = len(neg_cases) or 1
    return {
        "pos_count": len(pos_cases),
        "neg_count": len(neg_cases),
        "hit_at_3": round(hit_at_3 / n_pos, 4),
        "recall_at_5": round(recall_at_5 / n_pos, 4),
        "mrr": round(mrr_sum / n_pos, 4),
        "chunk_grounded_rate": round(chunk_grounded_hits / n_pos, 4) if mode == "hybrid" else None,
        "refusal_acc": round(refused_ok / n_neg, 4) if mode in ("doc_only", "hybrid") else None,
        "misses": misses,
        "false_positives": false_positives,
    }


def main_eval():
    cases = json.loads(EVAL_FILE.read_text(encoding="utf-8"))
    with TestClient(main.app) as client:
        stats = client.get("/api/chunks/stats").json()
        keyword_res = _eval_mode(client, cases, mode="keyword")
        tag_res = _eval_mode(client, cases, mode="tag")
        doc_res = _eval_mode(client, cases, mode="doc_only")
        hybrid_res = _eval_mode(client, cases, mode="hybrid")

    print(
        f"=== Phase 2 Step 1 Retrieval Evaluation ({hybrid_res['pos_count']} positive + {hybrid_res['neg_count']} negative cases) ==="
    )
    print(
        f"Chunks Indexed: {stats['total_chunks']} chunks across {stats['indexed_resources']}/{stats['published_resources']} published resources"
    )
    print(
        f"Keyword-Only (ILIKE)         -> Hit@3: {keyword_res['hit_at_3']:.2%}, Recall@5: {keyword_res['recall_at_5']:.2%}, MRR: {keyword_res['mrr']:.4f}"
    )
    print(
        f"Tag-Guided (Cross-Cat)       -> Hit@3: {tag_res['hit_at_3']:.2%}, Recall@5: {tag_res['recall_at_5']:.2%}, MRR: {tag_res['mrr']:.4f}"
    )
    print(
        f"Doc-Only Recommender         -> Hit@3: {doc_res['hit_at_3']:.2%}, Recall@5: {doc_res['recall_at_5']:.2%}, MRR: {doc_res['mrr']:.4f}, NegRefusal: {doc_res['refusal_acc']:.2%}"
    )
    print(
        f"Hybrid Chunk+Doc (BM25+RRF)  -> Hit@3: {hybrid_res['hit_at_3']:.2%}, Recall@5: {hybrid_res['recall_at_5']:.2%}, MRR: {hybrid_res['mrr']:.4f}, ChunkGrounded: {hybrid_res['chunk_grounded_rate']:.2%}, NegRefusal: {hybrid_res['refusal_acc']:.2%}"
    )
    if hybrid_res["misses"]:
        print("Hybrid Misses:", json.dumps(hybrid_res["misses"], ensure_ascii=False))
    if hybrid_res["false_positives"]:
        print("Hybrid Negative False Positives:", json.dumps(hybrid_res["false_positives"], ensure_ascii=False))


if __name__ == "__main__":
    main_eval()
