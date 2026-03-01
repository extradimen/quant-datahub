"""
价格数据：Parquet 存储，按需下载，自动增量更新
"""
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import yfinance as yf

from app.config import PRICE_DIR, PRICE_DATE_FORMAT, MAX_YEARS_RANGE
from app.locks import get_lock


def _parse_date(s: str) -> datetime:
    return datetime.strptime(s.strip()[:10], PRICE_DATE_FORMAT)


def _validate_range(start: str, end: str) -> None:
    start_d = _parse_date(start)
    end_d = _parse_date(end)
    if (end_d - start_d).days > MAX_YEARS_RANGE * 365:
        raise ValueError(f"单次查询区间不得超过 {MAX_YEARS_RANGE} 年")


def _price_path(symbol: str) -> Path:
    safe = symbol.replace("/", "-").upper()
    return PRICE_DIR / f"{safe}.parquet"


def _fetch_yf_history(symbol: str, start: datetime, end: datetime) -> pd.DataFrame:
    ticker = yf.Ticker(symbol)
    df = ticker.history(start=start, end=end, auto_adjust=True)
    if df.empty:
        return df
    df = df.reset_index()
    df["Date"] = pd.to_datetime(df["Date"]).dt.strftime(PRICE_DATE_FORMAT)
    df = df.rename(columns={
        "Date": "date",
        "Open": "open",
        "High": "high",
        "Low": "low",
        "Close": "close",
        "Volume": "volume",
    })
    return df[["date", "open", "high", "low", "close", "volume"]]


async def ensure_price_data(symbol: str, start: str, end: str) -> None:
    """确保本地有 [start, end] 区间的价格数据，不足则下载并合并。"""
    _validate_range(start, end)
    path = _price_path(symbol)
    start_d = _parse_date(start)
    end_d = _parse_date(end)

    lock = get_lock(symbol)
    async with lock:
        if not path.exists():
            df = _fetch_yf_history(symbol, start_d, end_d + timedelta(days=1))
            if not df.empty:
                df = df.drop_duplicates(subset=["date"]).sort_values("date")
                df.to_parquet(path, index=False)
            return

        df = pd.read_parquet(path)
        if df.empty:
            df = _fetch_yf_history(symbol, start_d, end_d + timedelta(days=1))
            if not df.empty:
                df = df.drop_duplicates(subset=["date"]).sort_values("date")
                df.to_parquet(path, index=False)
            return

        df["date"] = pd.to_datetime(df["date"])
        min_date = df["date"].min().to_pydatetime()
        max_date = df["date"].max().to_pydatetime()

        to_prepend = start_d < min_date
        to_append = end_d > max_date

        if to_prepend:
            extra = _fetch_yf_history(symbol, start_d, min_date)
            if not extra.empty:
                extra["date"] = pd.to_datetime(extra["date"])
                df = pd.concat([extra, df], ignore_index=True)
        if to_append:
            extra = _fetch_yf_history(symbol, max_date, end_d + timedelta(days=1))
            if not extra.empty:
                extra["date"] = pd.to_datetime(extra["date"])
                df = pd.concat([df, extra], ignore_index=True)

        if to_prepend or to_append:
            df = df.drop_duplicates(subset=["date"]).sort_values("date")
            df.to_parquet(path, index=False)


def get_price(symbol: str, start: str, end: str) -> list[dict]:
    """返回 [start, end] 区间的价格数据（只读，不触发下载）。"""
    path = _price_path(symbol)
    if not path.exists():
        return []
    df = pd.read_parquet(path)
    df["date"] = pd.to_datetime(df["date"]).dt.strftime(PRICE_DATE_FORMAT)
    df = df[(df["date"] >= start) & (df["date"] <= end)]
    return df.to_dict(orient="records")
