from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

BRIDGE_SCRIPT = Path(__file__).resolve().parent.parent / "bridge" / "mcp_bridge.mjs"


class AiToEarnClient:
    """通过 Node MCP 桥接调用 AiToEarn 官方接口。"""

    def __init__(self, api_key: str, base_url: str) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def call_tool(self, name: str, args: dict[str, Any] | None = None) -> Any:
        payload = json.dumps(args or {}, ensure_ascii=False)
        cmd = [
            "node",
            str(BRIDGE_SCRIPT),
            self.api_key,
            self.base_url,
            name,
            payload,
        ]
        logger.debug("MCP call: %s %s", name, payload)
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        stdout = (proc.stdout or "").strip()
        stderr = (proc.stderr or "").strip()

        if proc.returncode != 0:
            detail = stderr or stdout or "unknown MCP bridge error"
            raise RuntimeError(f"AiToEarn MCP 调用失败 [{name}]: {detail}")

        try:
            envelope = json.loads(stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"MCP 桥接返回非 JSON: {stdout}") from exc

        if not envelope.get("ok"):
            raise RuntimeError(envelope.get("error", "MCP bridge error"))

        return envelope.get("result")

    def list_task_market(self, page: int = 1, page_size: int = 20) -> Any:
        return self.call_tool(
            "listTaskMarket",
            {"page": page, "pageSize": page_size},
        )

    def get_task_detail(self, task_id: str) -> Any:
        return self.call_tool("getTaskDetail", {"taskId": task_id})

    def accept_task(self, task_id: str) -> Any:
        return self.call_tool("acceptTask", {"taskId": task_id})

    @staticmethod
    def extract_text(result: Any) -> str:
        if not isinstance(result, dict):
            return str(result)
        content = result.get("content", [])
        parts: list[str] = []
        if isinstance(content, list):
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    parts.append(str(item.get("text", "")))
        if parts:
            return "\n".join(parts)
        return json.dumps(result, ensure_ascii=False)

    def parse_json_text(self, result: Any) -> Any:
        text = self.extract_text(result)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"raw": text}