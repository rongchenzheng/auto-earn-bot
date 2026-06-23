from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(
            f"配置文件不存在: {path}\n请复制 example 文件: {path.with_name(path.stem.replace('.example', '') + '.example.yaml') if '.example' not in path.name else path}"
        )
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError(f"配置文件格式错误: {path}")
    return data


def load_settings() -> dict[str, Any]:
    path = ROOT / "config" / "settings.yaml"
    if not path.exists():
        path = ROOT / "config" / "settings.example.yaml"
    return _load_yaml(path)


def load_accounts() -> list[dict[str, Any]]:
    path = ROOT / "config" / "accounts.yaml"
    if not path.exists():
        path = ROOT / "config" / "accounts.example.yaml"
    data = _load_yaml(path)
    accounts = data.get("accounts", [])
    if not isinstance(accounts, list):
        raise ValueError("accounts.yaml 中 accounts 必须是列表")
    return accounts


def resolve_path(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else (ROOT / p).resolve()