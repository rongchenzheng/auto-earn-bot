from __future__ import annotations

from typing import Any

from .browser_executor import TaskAction

PLATFORM_ALIASES = {
    "douyin": "douyin",
    "抖音": "douyin",
    "xiaohongshu": "xiaohongshu",
    "xhs": "xiaohongshu",
    "小红书": "xiaohongshu",
    "bilibili": "bilibili",
    "b站": "bilibili",
    "哔哩哔哩": "bilibili",
}


def normalize_platform(value: str) -> str:
    key = (value or "").strip().lower()
    return PLATFORM_ALIASES.get(key, key)


def _walk_dicts(node: Any):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk_dicts(value)
    elif isinstance(node, list):
        for item in node:
            yield from _walk_dicts(item)


def extract_tasks(payload: Any) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    for item in _walk_dicts(payload):
        task_id = item.get("taskId") or item.get("id") or item.get("_id")
        if not task_id:
            continue
        title = item.get("title") or item.get("name") or ""
        platform = normalize_platform(
            str(item.get("platform") or item.get("plat") or item.get("channel") or "")
        )
        if not platform and title:
            for alias, normalized in PLATFORM_ALIASES.items():
                if alias in title.lower() or alias in title:
                    platform = normalized
                    break
        fan_limit = item.get("fanLimit") or item.get("followerLimit") or item.get("fansLimit")
        target_url = item.get("targetUrl") or item.get("url") or item.get("link") or ""
        if isinstance(task_id, str) and (title or platform or target_url):
            tasks.append(
                {
                    "task_id": str(task_id),
                    "title": str(title),
                    "platform": platform,
                    "fan_limit": fan_limit,
                    "target_url": str(target_url),
                    "raw": item,
                }
            )
    dedup: dict[str, dict[str, Any]] = {}
    for task in tasks:
        dedup[task["task_id"]] = task
    return list(dedup.values())


def infer_actions(title: str, raw: dict[str, Any] | None = None) -> list[str]:
    text = title.lower()
    if raw:
        text += " " + str(raw).lower()
    actions: list[str] = []
    if any(k in text for k in ["评论", "comment"]):
        actions.append("comment")
    if any(k in text for k in ["点赞", "like", "三连"]):
        actions.append("like")
    if any(k in text for k in ["收藏", "favorite", "collect"]):
        actions.append("favorite")
    if any(k in text for k in ["关注", "follow"]):
        actions.append("follow")
    if not actions:
        actions = ["like", "favorite", "comment"]
    return actions


def fan_limit_ok(fan_limit: Any, account_fan_count: int, prefer_unlimited: bool) -> bool:
    if fan_limit in (None, "", "不限", "unlimited"):
        return True
    if prefer_unlimited:
        try:
            return int(fan_limit) <= account_fan_count
        except (TypeError, ValueError):
            return True
    try:
        return int(fan_limit) <= account_fan_count
    except (TypeError, ValueError):
        return True


def to_task_action(task: dict[str, Any]) -> TaskAction | None:
    target_url = task.get("target_url") or ""
    if not target_url:
        return None
    return TaskAction(
        task_id=task["task_id"],
        platform=task.get("platform") or "",
        target_url=target_url,
        actions=infer_actions(task.get("title", ""), task.get("raw")),
        context=task.get("title", ""),
    )