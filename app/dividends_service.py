"""
分红与拆股：Parquet 存储
"""
from pathlib import Path

import pandas as pd
import yfinance as yf

from app.config import DIVIDENDS_DIR
from app.locks import get_lock


def _dividends_path(symbol: str) -> Path:
    safe = symbol.replace("/", "-").upper()
    return DIVIDENDS_DIR / f"{safe}.parquet"


def _fetch_dividends(symbol: str) -> pd.DataFrame:
    ticker = yf.Ticker(symbol)
    df = ticker.dividends
    if df is None or df.empty:
        return pd.DataFrame(columns=["date", "dividend"])
    df = df.reset_index()
    df.columns = ["date", "dividend"]
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    return df


async def ensure_dividends(symbol: str) -> None:
    """若本地无则下载并保存。"""
    path = _dividends_path(symbol)
    lock = get_lock(symbol)
    async with lock:
        if path.exists():
            return
        df = _fetch_dividends(symbol)
        if not df.empty:
            df.to_parquet(path, index=False)


def get_dividends(symbol: str) -> list[dict]:
    """返回分红数据。"""
    path = _dividends_path(symbol)
    if not path.exists():
        return []
    df = pd.read_parquet(path)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    return df.to_dict(orient="records")
