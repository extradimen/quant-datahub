"""
配置：路径、限制规则（从 config.json 读取，可调）
"""
import json
from pathlib import Path

# 项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config.json"

# 数据目录
DATA_DIR = BASE_DIR / "data"
PRICE_DIR = DATA_DIR / "price"
FUNDAMENTALS_DIR = DATA_DIR / "fundamentals"
DIVIDENDS_DIR = DATA_DIR / "dividends"
LOGS_DIR = BASE_DIR / "logs"
API_KEYS_PATH = DATA_DIR / "api_keys.json"

PRICE_DATE_FORMAT = "%Y-%m-%d"

# 默认限制（无配置文件时使用）
_DEFAULT_LIMITS = {
    "max_symbols_per_request": 5,
    "max_years_range": 10,
}


def _load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


_config = _load_config()
_limits = _config.get("limits") or {}
MAX_SYMBOLS_PER_REQUEST = _limits.get("max_symbols_per_request", _DEFAULT_LIMITS["max_symbols_per_request"])
MAX_YEARS_RANGE = _limits.get("max_years_range", _DEFAULT_LIMITS["max_years_range"])


def ensure_dirs():
    """确保数据目录与日志目录存在"""
    for d in (PRICE_DIR, FUNDAMENTALS_DIR, DIVIDENDS_DIR, LOGS_DIR):
        d.mkdir(parents=True, exist_ok=True)
