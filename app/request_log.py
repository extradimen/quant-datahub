"""
数据请求日志：按请求记录 api_key、路径、参数、响应条数/大小，便于后续按用户统计
"""
import json
from datetime import datetime
from pathlib import Path

from app.config import LOGS_DIR

REQUEST_LOG_PATH = LOGS_DIR / "requests.jsonl"


def _ensure_log_dir():
    LOGS_DIR.mkdir(parents=True, exist_ok=True)


def log_data_request(
    api_key: str,
    method: str,
    path: str,
    query: dict,
    response_rows: int | None = None,
    response_size_bytes: int | None = None,
) -> None:
    """追加一条数据请求日志（JSON Lines），便于后续统计。"""
    _ensure_log_dir()
    entry = {
        "ts": datetime.utcnow().isoformat() + "Z",
        "api_key": api_key,
        "method": method,
        "path": path,
        "query": query,
        "response_rows": response_rows,
        "response_size_bytes": response_size_bytes,
    }
    with open(REQUEST_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
