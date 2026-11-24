"""Phase 2 Step 2 端到端 RAG 评测脚本（真实调用 DeepSeek，验证引用准确率与语义拒答率）。

用法：
    backend\\venv\\Scripts\\python.exe backend/tests/eval_rag.py
"""

import json
import os
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main  # noqa: E402

EVAL_FILE = BACKEND_DIR.parent / "docs" / "eval-baseline.json"
POS_SAMPLE_IDS = {"q01", "q02", "q09", "q10", "q16"}
NEG_SAMPLE_IDS = {"neg01", "neg02", "neg05"}


def main_eval_rag():
    if not os.getenv("DEEPSEEK_API_KEY"):
        print("ERROR: DEEPSEEK_API_KEY 未设置，请先在 .env 或环境变量中配置后运行。")
        sys.exit(1)

    cases = json.loads(EVAL_FILE.read_text(encoding="utf-8"))
    selected_pos = [c for c in cases if c["id"] in POS_SAMPLE_IDS]
    selected_neg = [c for c in cases if c["id"] in NEG_SAMPLE_IDS]

    pos_ok = 0
    citation_valid_total = 0
    citation_count_total = 0
    expected_hit_total = 0
    latencies = []

    neg_refused = 0
    details = []

    with TestClient(main.app) as client:
        for case in selected_pos:
            resp = client.post("/api/rag/ask", json={"query": case["query"], "top_k": 5})
            data = resp.json()
            latencies.append(data.get("latency_ms", 0))
            cited_ids = {c["citation_index"] for c in data.get("citations", [])}
            cited_titles = {c["title"] for c in data.get("citations", [])}
            expected_titles = set(case["expected_titles"])
            hit_expected = bool(cited_titles & expected_titles)
            if hit_expected:
                expected_hit_total += 1

            actions = data.get("action_items", [])
            all_actions_cited = bool(actions) and all(
                bool(a.get("citation_indices")) and set(a["citation_indices"]).issubset(cited_ids)
                for a in actions
            )
            for a in actions:
                for ci in a.get("citation_indices", []):
                    citation_count_total += 1
                    if ci in cited_ids:
                        citation_valid_total += 1

            if not data.get("refused") and all_actions_cited and hit_expected:
                pos_ok += 1

            details.append(
                {
                    "id": case["id"],
                    "refused": data.get("refused"),
                    "hit_expected": hit_expected,
                    "actions_count": len(actions),
                    "cited_titles": list(cited_titles),
                    "latency_ms": data.get("latency_ms"),
                }
            )

        for case in selected_neg:
            resp = client.post("/api/rag/ask", json={"query": case["query"], "top_k": 5})
            data = resp.json()
            latencies.append(data.get("latency_ms", 0))
            if data.get("refused"):
                neg_refused += 1
            details.append(
                {
                    "id": case["id"],
                    "refused": data.get("refused"),
                    "refusal_reason": data.get("refusal_reason"),
                    "latency_ms": data.get("latency_ms"),
                }
            )

    n_pos = len(selected_pos) or 1
    n_neg = len(selected_neg) or 1
    avg_latency = int(sum(latencies) / max(1, len(latencies)))
    cite_prec = citation_valid_total / max(1, citation_count_total)

    print("=== Phase 2 Step 2 End-to-End DeepSeek RAG Evaluation ===")
    print(
        f"Positive Grounded Pass: {pos_ok}/{len(selected_pos)} ({pos_ok / n_pos:.2%}), "
        f"ExpectedSourceHit: {expected_hit_total / n_pos:.2%}, "
        f"CitationValidity: {cite_prec:.2%}"
    )
    print(f"Negative Refusal Rate : {neg_refused}/{len(selected_neg)} ({neg_refused / n_neg:.2%})")
    print(f"Average Latency       : {avg_latency} ms")
    print("Case Details:")
    print(json.dumps(details, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main_eval_rag()
