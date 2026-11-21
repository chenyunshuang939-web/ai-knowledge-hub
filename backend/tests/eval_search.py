"""基础检索基线评测脚本（Phase 1：纯关系型关键词检索 vs 交叉标签引导检索）。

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
    hit_at_3 = 0
    mrr_sum = 0.0
    details = []

    for case in cases:
        expected = set(case["expected_titles"])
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
        else:
            rec_data = client.get("/api/recommend", params={"q": case["query"], "limit": 10}).json()
            titles = [item["resource"]["title"] for item in rec_data["items"]]

        rank = next((idx + 1 for idx, t in enumerate(titles) if t in expected), None)
        if rank is not None and rank <= 3:
            hit_at_3 += 1
        if rank is not None:
            mrr_sum += 1.0 / rank
        details.append({"id": case["id"], "query": case["query"], "rank": rank, "total_returned": len(titles)})

    n = len(cases) or 1
    return {
        "total_cases": len(cases),
        "hit_at_3": round(hit_at_3 / n, 4),
        "mrr": round(mrr_sum / n, 4),
        "details": details,
    }


def main_eval():
    cases = json.loads(EVAL_FILE.read_text(encoding="utf-8"))
    with TestClient(main.app) as client:
        keyword_res = _eval_mode(client, cases, mode="keyword")
        tag_res = _eval_mode(client, cases, mode="tag")
        recommend_res = _eval_mode(client, cases, mode="recommend")

    print("=== Search & Dilemma Match Evaluation ===")
    print(f"Keyword-Only (ILIKE)      -> Hit@3: {keyword_res['hit_at_3']:.2%}, MRR: {keyword_res['mrr']:.4f}")
    print(f"Tag-Guided (Cross-Cat)    -> Hit@3: {tag_res['hit_at_3']:.2%}, MRR: {tag_res['mrr']:.4f}")
    print(f"Local Dilemma (/recommend)-> Hit@3: {recommend_res['hit_at_3']:.2%}, MRR: {recommend_res['mrr']:.4f}")


if __name__ == "__main__":
    main_eval()
