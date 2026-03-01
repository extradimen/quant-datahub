"""
按 symbol 加锁，防止同一标的并发下载冲突
"""
import asyncio
from collections import defaultdict

_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)


def get_lock(symbol: str) -> asyncio.Lock:
    return _locks[symbol.upper()]
