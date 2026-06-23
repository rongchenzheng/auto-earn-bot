from __future__ import annotations

import argparse
import logging

from .account_manager import AccountManager
from .browser_executor import BrowserExecutor
from .comment_ai import CommentGenerator
from .config_loader import load_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="首次登录并保存浏览器会话")
    parser.add_argument("--account", required=True, help="账号 ID，对应 accounts.yaml 中的 id")
    args = parser.parse_args()

    settings = load_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    manager = AccountManager()
    account = next((a for a in manager.accounts if a.id == args.account), None)
    if not account:
        raise SystemExit(f"未找到账号: {args.account}")

    browser = BrowserExecutor(settings, CommentGenerator(settings))
    browser.login_interactive(account)
    print(f"会话已保存到: {account.browser_profile}")


if __name__ == "__main__":
    main()