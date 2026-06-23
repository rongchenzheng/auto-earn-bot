from __future__ import annotations

import argparse
import logging
from pathlib import Path

from .config_loader import ROOT, load_settings
from .scheduler import TaskScheduler


def setup_logging(settings: dict) -> None:
    log_cfg = settings.get("logging", {})
    level = getattr(logging, str(log_cfg.get("level", "INFO")).upper(), logging.INFO)
    log_file = log_cfg.get("file", "./logs/auto-earn.log")
    log_path = Path(log_file)
    if not log_path.is_absolute():
        log_path = ROOT / log_path
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_path, encoding="utf-8"),
        ],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Auto Earn Bot - 多账号任务助手")
    parser.add_argument("--once", action="store_true", help="自动执行模式：只执行一轮，不循环")
    parser.add_argument("--review", action="store_true", help="半自动模式：只生成任务审核队列，不接单、不发布")
    parser.add_argument("--page-size", type=int, default=30, help="--review 模式下每个 API Key 拉取的任务数")
    parser.add_argument("--output-dir", default="./data", help="--review 模式下队列输出目录")
    args = parser.parse_args()

    settings = load_settings()
    setup_logging(settings)
    scheduler = TaskScheduler(settings)

    if args.review:
        scheduler.collect_review_queue(page_size=args.page_size, output_dir=args.output_dir)
    elif args.once:
        scheduler.run_once()
    else:
        scheduler.run_forever()


if __name__ == "__main__":
    main()
