from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass
from typing import Any

from playwright.sync_api import BrowserContext, Page, sync_playwright

from .account_manager import Account
from .comment_ai import CommentGenerator

logger = logging.getLogger(__name__)

PLATFORM_URLS = {
    "douyin": "https://www.douyin.com",
    "xiaohongshu": "https://www.xiaohongshu.com",
    "bilibili": "https://www.bilibili.com",
}


@dataclass
class TaskAction:
    task_id: str
    platform: str
    target_url: str
    actions: list[str]
    context: str = ""


class BrowserExecutor:
    def __init__(self, settings: dict[str, Any], comment_ai: CommentGenerator) -> None:
        browser_cfg = settings.get("browser", {})
        self.headless = bool(browser_cfg.get("headless", False))
        self.slow_mo_ms = int(browser_cfg.get("slow_mo_ms", 100))
        self.comment_ai = comment_ai

    def login_interactive(self, account: Account, timeout_sec: int = 300) -> None:
        account.browser_profile.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(account.browser_profile),
                headless=False,
                slow_mo=self.slow_mo_ms,
            )
            page = context.pages[0] if context.pages else context.new_page()
            start_url = PLATFORM_URLS.get(account.platform, "https://www.baidu.com")
            page.goto(start_url, wait_until="domcontentloaded")
            logger.info(
                "请在弹出的浏览器中登录 [%s / %s]，完成后回到终端按 Enter",
                account.id,
                account.platform,
            )
            input("登录完成后按 Enter 继续...")
            context.close()

    def execute(self, account: Account, action: TaskAction) -> bool:
        account.browser_profile.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(account.browser_profile),
                headless=self.headless,
                slow_mo=self.slow_mo_ms,
            )
            try:
                page = context.pages[0] if context.pages else context.new_page()
                page.goto(action.target_url, wait_until="domcontentloaded", timeout=60000)
                self._human_delay(account)
                for step in action.actions:
                    self._run_action(page, account, action, step)
                    self._human_delay(account)
                logger.info("任务执行完成 account=%s task=%s", account.id, action.task_id)
                return True
            except Exception as exc:
                logger.exception("任务执行失败 account=%s task=%s error=%s", account.id, action.task_id, exc)
                return False
            finally:
                context.close()

    def _human_delay(self, account: Account) -> None:
        delay = random.randint(account.min_interval_sec, account.max_interval_sec)
        logger.info("等待 %s 秒（防风控）...", delay)
        time.sleep(delay)

    def _run_action(self, page: Page, account: Account, action: TaskAction, step: str) -> None:
        step = step.lower()
        if step in {"like", "点赞"}:
            self._try_click(page, [
                "button[aria-label*='赞']",
                "[class*='like']",
                "svg[class*='like']",
            ])
        elif step in {"favorite", "collect", "收藏"}:
            self._try_click(page, [
                "button[aria-label*='收藏']",
                "[class*='collect']",
                "[class*='favorite']",
            ])
        elif step in {"follow", "关注"}:
            self._try_click(page, [
                "button:has-text('关注')",
                "[class*='follow']",
            ])
        elif step in {"comment", "评论"}:
            text = self.comment_ai.generate(account.platform, action.context)
            self._try_comment(page, text)
        else:
            logger.warning("未知动作，已跳过: %s", step)

    @staticmethod
    def _try_click(page: Page, selectors: list[str]) -> None:
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if locator.count() > 0:
                    locator.click(timeout=5000)
                    logger.info("点击成功: %s", selector)
                    return
            except Exception:
                continue
        logger.warning("未找到可点击元素: %s", selectors)

    @staticmethod
    def _try_comment(page: Page, text: str) -> None:
        selectors = [
            "textarea",
            "[contenteditable='true']",
            "div[role='textbox']",
        ]
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if locator.count() > 0:
                    locator.click(timeout=5000)
                    locator.fill(text)
                    page.keyboard.press("Enter")
                    logger.info("评论已发送: %s", text)
                    return
            except Exception:
                continue
        logger.warning("未找到评论输入框，跳过评论")