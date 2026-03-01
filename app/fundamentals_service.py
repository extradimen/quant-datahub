"""
财务数据：JSON 存储，按需下载，有更新时再拉
"""
import json
import math
from datetime import date, datetime
from pathlib import Path

import numpy as np
import yfinance as yf

from app.config import FUNDAMENTALS_DIR
from app.locks import get_lock


def _fundamentals_path(symbol: str) -> Path:
    safe = symbol.replace("/", "-").upper()
    return FUNDAMENTALS_DIR / f"{safe}.json"


def _json_serializable(obj):
    """将 numpy/pandas 标量及 nan/inf 转为 JSON 可序列化类型。"""
    if obj is None:
        return None
    if hasattr(obj, "isoformat"):  # datetime, date, Timestamp
        return obj.isoformat() if callable(getattr(obj, "isoformat")) else str(obj)
    if isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    if isinstance(obj, (np.floating, np.float64, np.float32)):
        x = float(obj)
        if math.isfinite(x):
            return x
        return None
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (datetime, date)):
        return obj.isoformat() if hasattr(obj, "isoformat") else str(obj)
    if hasattr(obj, "item"):
        return obj.item()
    return obj


def _sanitize_dict(d):
    """递归清理 dict，使所有键与值可 JSON 序列化。"""
    if d is None:
        return None
    if isinstance(d, dict):
        return {str(k) if not isinstance(k, str) else k: _sanitize_dict(v) for k, v in d.items()}
    if isinstance(d, (list, tuple)):
        return [_sanitize_dict(x) for x in d]
    return _json_serializable(d)


def _fetch_fundamentals(symbol: str) -> dict:
    ticker = yf.Ticker(symbol)
    info = ticker.info
    income = ticker.income_stmt
    balance = ticker.balance_sheet
    cash = ticker.cashflow

    def _df_to_records(df):
        if df is None or df.empty:
            return {}
        return _sanitize_dict(df.to_dict(orient="index"))

    data = {
        "last_update": None,
        "info": _sanitize_dict({k: v for k, v in (info or {}).items() if v is not None and not (isinstance(v, (list, dict)) and len(str(v)) > 5000)}),
        "income_statement": _df_to_records(income),
        "balance_sheet": _df_to_records(balance),
        "cash_flow": _df_to_records(cash),
    }
    return data


async def ensure_fundamentals(symbol: str) -> dict:
    """若本地无或需更新，则拉取并保存；返回当前财务数据。"""
    path = _fundamentals_path(symbol)
    lock = get_lock(symbol)
    async with lock:
        data = _fetch_fundamentals(symbol)
        from datetime import datetime
        data["last_update"] = datetime.utcnow().strftime("%Y-%m-%d")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return data


def get_fundamentals(symbol: str) -> dict | None:
    """仅读本地，不存在或损坏则返回 None。"""
    path = _fundamentals_path(symbol)
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None
