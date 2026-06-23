from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from .config_loader import load_accounts, resolve_path


@dataclass
class Account:
    id: str
    platform: str
    aitoearn_api_key: str
    browser_profile: Path
    fan_count: int = 0
    daily_limit: int = 30
    min_interval_sec: int = 45
    max_interval_sec: int = 120
    enabled: bool = True
    completed_today: int = field(default=0, init=False)

    def can_accept_more(self) -> bool:
        return self.enabled and self.completed_today < self.daily_limit

    def record_completion(self) -> None:
        self.completed_today += 1


class AccountManager:
    def __init__(self, state_file: Path | None = None) -> None:
        self.state_file = state_file or resolve_path("./data/account_state.json")
        self._state = self._load_state()
        self.accounts = self._load_accounts()

    def _load_accounts(self) -> list[Account]:
        raw_accounts = load_accounts()
        accounts: list[Account] = []
        for item in raw_accounts:
            if not item.get("enabled", True):
                continue
            account = Account(
                id=str(item["id"]),
                platform=str(item["platform"]),
                aitoearn_api_key=str(item["aitoearn_api_key"]),
                browser_profile=resolve_path(str(item["browser_profile"])),
                fan_count=int(item.get("fan_count", 0)),
                daily_limit=int(item.get("daily_limit", 30)),
                min_interval_sec=int(item.get("min_interval_sec", 45)),
                max_interval_sec=int(item.get("max_interval_sec", 120)),
                enabled=bool(item.get("enabled", True)),
            )
            today = self._state.get("daily", {}).get(account.id, {})
            if today.get("date") == date.today().isoformat():
                account.completed_today = int(today.get("count", 0))
            accounts.append(account)
        return accounts

    def _load_state(self) -> dict[str, Any]:
        if not self.state_file.exists():
            return {"daily": {}}
        with self.state_file.open("r", encoding="utf-8") as f:
            return json.load(f)

    def save_state(self) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        daily: dict[str, Any] = {}
        today = date.today().isoformat()
        for account in self.accounts:
            daily[account.id] = {"date": today, "count": account.completed_today}
        self._state["daily"] = daily
        with self.state_file.open("w", encoding="utf-8") as f:
            json.dump(self._state, f, ensure_ascii=False, indent=2)

    def get_by_platform(self, platform: str) -> list[Account]:
        return [a for a in self.accounts if a.platform == platform and a.can_accept_more()]

    def get_by_api_key(self, api_key: str) -> list[Account]:
        return [a for a in self.accounts if a.aitoearn_api_key == api_key and a.can_accept_more()]