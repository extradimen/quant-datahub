"""
API Key：创建、删除、校验；存储于 data/api_keys.json
"""
import json
import secrets
from pathlib import Path

from app.config import API_KEYS_PATH, DATA_DIR, _load_config

KEY_PREFIX = "qdh_"


def _ensure_file():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not API_KEYS_PATH.exists():
        _save({})


def _load() -> dict:
    _ensure_file()
    with open(API_KEYS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(data: dict) -> None:
    API_KEYS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(API_KEYS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def create_key() -> str:
    """生成并持久化一个新 API Key，返回该 key。"""
    cfg = _load_config()
    key_cfg = cfg.get("api_key") or {}
    prefix = key_cfg.get("prefix", KEY_PREFIX)
    nbytes = key_cfg.get("key_byte_length", 32)
    raw = secrets.token_urlsafe(nbytes)
    key = f"{prefix}{raw}"
    data = _load()
    data.setdefault("keys", {})
    data["keys"][key] = {"created_at": None}  # 可后续用 datetime
    _save(data)
    return key


def delete_key(api_key: str) -> bool:
    """删除指定 API Key，存在则删除并返回 True，否则返回 False。"""
    data = _load()
    keys = data.get("keys") or {}
    if api_key not in keys:
        return False
    del keys[api_key]
    data["keys"] = keys
    _save(data)
    return True


def validate_key(api_key: str | None) -> bool:
    """校验 API Key 是否有效（存在且未删除）。"""
    if not api_key or not api_key.strip():
        return False
    data = _load()
    keys = data.get("keys") or {}
    return api_key.strip() in keys
