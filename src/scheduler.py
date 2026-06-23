from __future__ import annotations

import html
import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from .account_manager import Account, AccountManager
from .aitoearn_client import AiToEarnClient
from .browser_executor import BrowserExecutor
from .comment_ai import CommentGenerator
from .config_loader import ROOT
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
        """自动执行模式：保留原有能力。

        注意：该模式会接单并尝试在浏览器中执行互动动作，可能不适合生产使用。
        推荐优先使用 collect_review_queue() 生成半自动人工审核队列。
        """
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

    def collect_review_queue(self, page_size: int = 30, output_dir: str = "./data") -> list[dict[str, Any]]:
        """半自动合规模式：只拉取任务并生成评论建议，不自动接单、不自动发布。

        产物：
        - data/task_queue.json：机器可读任务队列
        - data/task_queue.html：人工审核看板，可点击打开目标链接
        """
        out_dir = self._resolve_output_dir(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        queue: list[dict[str, Any]] = []
        api_keys = {a.aitoearn_api_key for a in self.account_manager.accounts if a.enabled}
        for api_key in api_keys:
            if api_key.startswith("你的"):
                logger.warning("检测到未配置的 API Key，请编辑 config/accounts.yaml")
                continue
            client = AiToEarnClient(api_key, self.base_url)
            try:
                raw = client.list_task_market(page=1, page_size=page_size)
                payload = client.parse_json_text(raw)
                tasks = self._filter_tasks(payload)
                logger.info("API Key ...%s 待审核任务 %s 个", api_key[-6:], len(tasks))
                for task in tasks:
                    account = self._pick_account_for_task(api_key, task)
                    if not account:
                        continue
                    enriched = self._try_enrich_task(client, task)
                    action = to_task_action(enriched)
                    suggested_comment = ""
                    actions = action.actions if action else []
                    if any(step.lower() in {"comment", "评论"} for step in actions):
                        suggested_comment = self.comment_ai.generate(account.platform, action.context if action else enriched.get("title", ""))

                    queue.append(
                        {
                            "task_id": enriched.get("task_id"),
                            "title": enriched.get("title", ""),
                            "platform": enriched.get("platform", ""),
                            "target_url": enriched.get("target_url", ""),
                            "actions": actions,
                            "suggested_comment": suggested_comment,
                            "account_id": account.id,
                            "api_key_suffix": api_key[-6:],
                            "fan_limit": enriched.get("fan_limit"),
                            "status": "待人工审核",
                            "created_at": datetime.now().isoformat(timespec="seconds"),
                            "note": "请人工确认任务要求、登录状态和评论内容后再手动执行/提交。",
                        }
                    )
            except Exception as exc:
                logger.error("生成审核队列失败: %s", exc)

        json_path = out_dir / "task_queue.json"
        html_path = out_dir / "task_queue.html"
        json_path.write_text(json.dumps(queue, ensure_ascii=False, indent=2), encoding="utf-8")
        html_path.write_text(self._render_review_html(queue), encoding="utf-8")
        logger.info("已生成审核队列：%s", json_path)
        logger.info("已生成人工看板：%s", html_path)
        return queue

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

            merged = self._try_enrich_task(client, task)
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

    def _pick_account_for_task(self, api_key: str, task: dict[str, Any]) -> Account | None:
        platform = task.get("platform") or ""
        accounts = self.account_manager.get_by_platform(platform)
        accounts = [a for a in accounts if a.aitoearn_api_key == api_key and a.can_accept_more()]
        return accounts[0] if accounts else None

    def _try_enrich_task(self, client: AiToEarnClient, task: dict[str, Any]) -> dict[str, Any]:
        task_id = task.get("task_id")
        if not task_id:
            return task
        try:
            detail_raw = client.get_task_detail(str(task_id))
            detail = client.parse_json_text(detail_raw)
            detail_tasks = extract_tasks(detail)
            return {**task, **detail_tasks[0]} if detail_tasks else task
        except Exception as exc:
            logger.warning("获取任务详情失败 task=%s: %s", task_id, exc)
            return task

    @staticmethod
    def _resolve_output_dir(output_dir: str) -> Path:
        path = Path(output_dir)
        return path if path.is_absolute() else (ROOT / path).resolve()

    @staticmethod
    def _render_review_html(queue: list[dict[str, Any]]) -> str:
        rows = []
        for item in queue:
            url = str(item.get("target_url") or "")
            safe_url = html.escape(url, quote=True)
            link = f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer">打开链接</a>' if url else "缺少链接"
            rows.append(
                "<tr>"
                f"<td>{html.escape(str(item.get('created_at', '')))}</td>"
                f"<td>{html.escape(str(item.get('platform', '')))}</td>"
                f"<td>{html.escape(str(item.get('account_id', '')))}</td>"
                f"<td>{html.escape(str(item.get('task_id', '')))}</td>"
                f"<td>{html.escape(str(item.get('title', '')))}</td>"
                f"<td>{html.escape(', '.join(item.get('actions') or []))}</td>"
                f"<td><code>{html.escape(str(item.get('suggested_comment', '')))}</code></td>"
                f"<td>{link}</td>"
                f"<td>{html.escape(str(item.get('status', '')))}</td>"
                "</tr>"
            )
        return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Auto Earn Bot 人工审核队列</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; margin: 24px; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #ddd; padding: 8px; vertical-align: top; }}
    th {{ background: #f6f8fa; position: sticky; top: 0; }}
    code {{ white-space: pre-wrap; }}
    .notice {{ background: #fff8c5; border: 1px solid #f0d000; padding: 12px; margin-bottom: 16px; }}
  </style>
</head>
<body>
  <h1>Auto Earn Bot 人工审核队列</h1>
  <div class="notice">本页面只用于人工审核和辅助打开链接。请确认任务要求、平台规则、账号授权和评论内容后再手动操作。</div>
  <table>
    <thead>
      <tr><th>时间</th><th>平台</th><th>建议账号</th><th>任务ID</th><th>标题</th><th>动作</th><th>AI评论建议</th><th>链接</th><th>状态</th></tr>
    </thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
</body>
</html>
"""
