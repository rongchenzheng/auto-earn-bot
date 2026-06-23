from __future__ import annotations

import logging
import time
from typing import Any

from .account_manager import Account, AccountManager
from .aitoearn_client import AiToEarnClient
from .browser_executor import BrowserExecutor, TaskAction
from .comment_ai import CommentGenerator
from .task_parser import extract_tasks, fan_limit_ok, to_task_action

logger = logging.getLogger(__name__)


class TaskScheduler:
    def __init__(self, settings: dict[str, Any]) -> None:
        self.settings = settings
        self.account_manager = AccountManager()
        self.comment_ai = CommentGenerator(settings)
        self.browser = BrowserExecutor(settings, self.comment_ai)
        scheduler_cfg = settings.get("scheduler", {})
        self.poll_interval = int(scheduler_cfg.get("poll_interval_sec", 300))
        self.max_tasks_per_cycle = int(scheduler_cfg.get("max_tasks_per_cycle", 3))
        self.task_filter = settings.get("task_filter", {})
        self.base_url = settings.get("aitoearn", {}).get("base_url", "https://aitoearn.cn/api")

    def run_forever(self) -> None:
        logger.info("调度器启动，轮询间隔 %s 秒", self.poll_interval)
        while True:
            try:
                self.run_once()
            except Exception:
                logger.exception("本轮调度异常")
            time.sleep(self.poll_interval)

    def run_once(self) -> None:
        api_keys = {a.aitoearn_api_key for a in self.account_manager.accounts if a.enabled}
        for api_key in api_keys:
            if api_key.startswith("你的"):
                logger.warning("检测到未配置的 API Key，请编辑 config/accounts.yaml")
                continue
            client = AiToEarnClient(api_key, self.base_url)
            try:
                raw = client.list_task_market(page=1, page_size=30)
                payload = client.parse_json_text(raw)
                tasks = self._filter_tasks(payload)
                logger.info("API Key ...%s 可接任务 %s 个", api_key[-6:], len(tasks))
                self._dispatch_tasks(client, api_key, tasks)
            except Exception as exc:
                logger.error("拉取任务失败: %s", exc)

    def _filter_tasks(self, payload: Any) -> list[dict[str, Any]]:
        tasks = extract_tasks(payload)
        prefer_unlimited = bool(self.task_filter.get("prefer_unlimited_fans", True))
        allowed_platforms = set(self.task_filter.get("platforms") or [])
        filtered: list[dict[str, Any]] = []
        for task in tasks:
            platform = task.get("platform") or ""
            if allowed_platforms and platform not in allowed_platforms:
                continue
            candidates = self.account_manager.get_by_platform(platform)
            if not candidates:
                continue
            account = candidates[0]
            if not fan_limit_ok(task.get("fan_limit"), account.fan_count, prefer_unlimited):
                continue
            filtered.append(task)
        return filtered

    def _dispatch_tasks(self, client: AiToEarnClient, api_key: str, tasks: list[dict[str, Any]]) -> None:
        handled = 0
        for task in tasks:
            if handled >= self.max_tasks_per_cycle:
                break
            platform = task.get("platform") or ""
            accounts = self.account_manager.get_by_platform(platform)
            accounts = [a for a in accounts if a.aitoearn_api_key == api_key and a.can_accept_more()]
            if not accounts:
                continue

            account = accounts[0]
            task_id = task["task_id"]
            try:
                accept_result = client.accept_task(task_id)
                logger.info("接单成功 task=%s account=%s result=%s", task_id, account.id, client.extract_text(accept_result)[:200])
            except Exception as exc:
                logger.warning("接单失败 task=%s: %s", task_id, exc)
                continue

            detail_raw = client.get_task_detail(task_id)
            detail = client.parse_json_text(detail_raw)
            detail_tasks = extract_tasks(detail)
            merged = {**task, **detail_tasks[0]} if detail_tasks else task
            action = to_task_action(merged)
            if not action:
                logger.warning("任务缺少 target_url，需手动在 AiToEarn 查看: %s", task_id)
                handled += 1
                continue

            success = self.browser.execute(account, action)
            if success:
                account.record_completion()
                self.account_manager.save_state()
            handled += 1