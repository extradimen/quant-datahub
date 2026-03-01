"""
期权链：按需下载，可选缓存，默认不长期保存（内存/临时）
"""
from datetime import datetime

import yfinance as yf


# 简单内存缓存，重启即清空；不写盘
_options_cache: dict[str, tuple[datetime, dict]] = {}
CACHE_TTL_SECONDS = 300  # 5 分钟


def _fetch_options(symbol: str) -> dict:
    ticker = yf.Ticker(symbol)
    expirations = ticker.options
    if not expirations:
        return {"expirations": [], "calls": {}, "puts": {}}
    result = {"expirations": list(expirations), "calls": {}, "puts": {}}
    for exp in expirations[:5]:  # 最多 5 个到期日
        opt = ticker.option_chain(exp)
        if opt.calls is not None and not opt.calls.empty:
            result["calls"][exp] = opt.calls.to_dict(orient="records")
        if opt.puts is not None and not opt.puts.empty:
            result["puts"][exp] = opt.puts.to_dict(orient="records")
    return result


async def get_options(symbol: str, use_cache: bool = True) -> dict:
    """获取期权链；use_cache=True 时 5 分钟内复用缓存。"""
    now = datetime.utcnow()
    key = symbol.upper()
    if use_cache and key in _options_cache:
        ts, data = _options_cache[key]
        if (now - ts).total_seconds() < CACHE_TTL_SECONDS:
            return data
    data = _fetch_options(symbol)
    _options_cache[key] = (now, data)
    return data
