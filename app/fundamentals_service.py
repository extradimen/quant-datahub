"""
财务数据：JSON 存储，按需下载，有更新时再拉
"""
import json
from pathlib import Path

import yfinance as yf

from app.config import FUNDAMENTALS_DIR
from app.locks import get_lock


def _fundamentals_path(symbol: str) -> Path:
    safe = symbol.replace("/", "-").upper()
    return FUNDAMENTALS_DIR / f"{safe}.json"


def _fetch_fundamentals(symbol: str) -> dict:
    ticker = yf.Ticker(symbol)
    info = ticker.info
    income = ticker.income_stmt
    balance = ticker.balance_sheet
    cash = ticker.cashflow

    def _df_to_records(df):
        if df is None or df.empty:
            return {}
        return df.to_dict(orient="index")

    data = {
        "last_update": None,
        "info": {k: v for k, v in info.items() if v is not None and not (isinstance(v, (list, dict)) and len(str(v)) > 5000)},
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
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
        return data


def get_fundamentals(symbol: str) -> dict | None:
    """仅读本地，不存在返回 None。"""
    path = _fundamentals_path(symbol)
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
