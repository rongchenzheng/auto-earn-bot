from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .config_loader import ROOT, load_settings
from .main import setup_logging
from .scheduler import TaskScheduler

logger = logging.getLogger(__name__)

DATA_DIR = ROOT / "data"
QUEUE_FILE = DATA_DIR / "task_queue.json"
TEMPLATES_DIR = ROOT / "templates"
STATIC_DIR = ROOT / "static"

app = FastAPI(title="Auto Earn Bot 个人面板")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def _load_queue() -> list[dict[str, Any]]:
    if not QUEUE_FILE.exists():
        return []
    try:
        data = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception as exc:
        logger.warning("读取任务队列失败: %s", exc)
        return []


def _save_queue(queue: list[dict[str, Any]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    QUEUE_FILE.write_text(json.dumps(queue, ensure_ascii=False, indent=2), encoding="utf-8")


def _find_task(queue: list[dict[str, Any]], task_id: str) -> dict[str, Any] | None:
    for item in queue:
        if str(item.get("task_id")) == str(task_id):
            return item
    return None


@app.get("/")
def index(request: Request, platform: str = "", status: str = "", q: str = ""):
    queue = _load_queue()
    filtered = queue
    if platform:
        filtered = [item for item in filtered if item.get("platform") == platform]
    if status:
        filtered = [item for item in filtered if item.get("status") == status]
    if q:
        q_lower = q.lower()
        filtered = [
            item
            for item in filtered
            if q_lower in str(item.get("title", "")).lower()
            or q_lower in str(item.get("task_id", "")).lower()
            or q_lower in str(item.get("suggested_comment", "")).lower()
        ]

    platforms = sorted({str(item.get("platform")) for item in queue if item.get("platform")})
    statuses = sorted({str(item.get("status")) for item in queue if item.get("status")})
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "queue": filtered,
            "total": len(queue),
            "shown": len(filtered),
            "platforms": platforms,
            "statuses": statuses,
            "selected_platform": platform,
            "selected_status": status,
            "q": q,
            "queue_file": str(QUEUE_FILE),
        },
    )


@app.post("/refresh")
def refresh(page_size: int = Form(30)):
    settings = load_settings()
    setup_logging(settings)
    scheduler = TaskScheduler(settings)
    scheduler.collect_review_queue(page_size=page_size, output_dir="./data")
    return RedirectResponse(url="/", status_code=303)


@app.post("/task/{task_id}/status")
def update_status(task_id: str, status: str = Form(...)):
    queue = _load_queue()
    item = _find_task(queue, task_id)
    if item is not None:
        item["status"] = status
        _save_queue(queue)
    return RedirectResponse(url="/", status_code=303)


@app.post("/task/{task_id}/note")
def update_note(task_id: str, note: str = Form("")):
    queue = _load_queue()
    item = _find_task(queue, task_id)
    if item is not None:
        item["note"] = note
        _save_queue(queue)
    return RedirectResponse(url="/", status_code=303)


def main() -> None:
    import uvicorn

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    uvicorn.run("src.web_app:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()
