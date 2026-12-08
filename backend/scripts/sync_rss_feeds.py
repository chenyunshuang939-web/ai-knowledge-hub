"""定时/手动批量采集脚本：轮询已启用的 RSS/Atom 优质订阅源，抽取全文并写入 pending_review 待核验队列。

可配合 Windows 任务计划程序或 cron 每日自动运行，严格遵守「人工核验后发布」质量闸门。

用法：
    backend\\venv\\Scripts\\python.exe backend/scripts/sync_rss_feeds.py --limit 3
"""

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from db import ensure_schema  # noqa: E402
from routers.feeds import list_feeds  # noqa: E402
from services.feed_ingestor import sync_single_feed  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="拉取已订阅 RSS 源最新全文进入待核验队列")
    parser.add_argument("--limit", type=int, default=3, help="每个源最多拉取最新篇数（默认 3）")
    parser.add_argument("--no-ai", action="store_true", help="关闭 DeepSeek 自动导读与 6x28 预分类")
    args = parser.parse_args()

    ensure_schema()
    feeds = [f for f in list_feeds() if f.enabled]
    if not feeds:
        print("暂无已启用的订阅源，请先在前端「全网优质源采集」中添加或导入默认源。")
        return

    total_new = 0
    for feed in feeds:
        try:
            res = sync_single_feed(feed.id, limit=args.limit, ai_enrich=(not args.no_ai))
            total_new += res.inserted_pending
            print(
                f"[{feed.name}] fetched={res.fetched}, inserted_pending={res.inserted_pending}, "
                f"skipped={res.skipped_duplicate}, failed={res.failed}"
            )
        except Exception as exc:
            print(f"[{feed.name}] FAILED: {exc}")

    print(f"Done. Total new pending_review items: {total_new}")


if __name__ == "__main__":
    main()
