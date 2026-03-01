"""
Quant DataHub - FastAPI 入口
"""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, HTTPException, Depends, Request, Body
from fastapi.security import APIKeyHeader, HTTPBearer, HTTPAuthorizationCredentials

from app.config import ensure_dirs, MAX_SYMBOLS_PER_REQUEST, MAX_YEARS_RANGE
from app.api_keys import create_key, delete_key, validate_key
from app.request_log import log_data_request
from app.price_service import ensure_price_data, get_price
from app.fundamentals_service import ensure_fundamentals, get_fundamentals
from app.dividends_service import ensure_dividends, get_dividends
from app.options_service import get_options

# 请求头：优先 Authorization: Bearer <key>，其次 X-API-Key: <key>
_bearer_scheme = HTTPBearer(auto_error=False)
_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def require_api_key(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    x_api_key: str | None = Depends(_api_key_header),
) -> str:
    """从请求头解析并校验 API Key，无效则 401。"""
    key = None
    if credentials and credentials.credentials:
        key = credentials.credentials.strip()
    if not key and x_api_key:
        key = x_api_key.strip()
    if not key or not validate_key(key):
        raise HTTPException(401, "缺少或无效的 API Key，请使用请求头 Authorization: Bearer <key> 或 X-API-Key: <key>")
    return key


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_dirs()
    yield


app = FastAPI(
    title="Quant DataHub",
    description="量化投资数据中台：多资产、按需下载、自动增量更新；数据接口需在请求头携带 API Key",
    lifespan=lifespan,
)


# ---------- API Key 管理（无需 key，供外部服务调用） ----------
@app.post("/api-keys")
async def api_create_key():
    """创建新的 API Key，响应中返回该 key，请妥善保存。"""
    key = create_key()
    return {"api_key": key}


@app.delete("/api-keys")
async def api_delete_key(body: dict = Body(...)):
    """删除指定的 API Key。请求体：{"api_key": "qdh_xxx"}。"""
    api_key = body.get("api_key") if isinstance(body, dict) else None
    if not api_key or not str(api_key).strip():
        raise HTTPException(400, "请求体需包含 api_key 字段")
    if not delete_key(str(api_key).strip()):
        raise HTTPException(404, "未找到该 API Key")
    return {"ok": True, "message": "已删除"}


# ---------- 价格（需 API Key + 写日志） ----------
@app.get("/price", response_model=list)
async def api_price(
    request: Request,
    symbol: str = Query(..., description="标的代码，如 AAPL, BTC-USD"),
    start: str = Query(..., description="开始日期 YYYY-MM-DD"),
    end: str = Query(..., description="结束日期 YYYY-MM-DD"),
    api_key: str = Depends(require_api_key),
):
    """获取价格数据；请求头需带 API Key。"""
    symbols = [s.strip() for s in symbol.split(",") if s.strip()]
    if len(symbols) > MAX_SYMBOLS_PER_REQUEST:
        raise HTTPException(400, f"单次最多查询 {MAX_SYMBOLS_PER_REQUEST} 只标的")
    if len(symbols) == 0:
        raise HTTPException(400, "请提供至少一个 symbol")

    # 单标的
    sym = symbols[0]
    try:
        await ensure_price_data(sym, start, end)
    except ValueError as e:
        raise HTTPException(400, str(e))
    data = get_price(sym, start, end)
    log_data_request(
        api_key=api_key,
        method=request.method,
        path=request.url.path,
        query=dict(request.query_params),
        response_rows=len(data),
        response_size_bytes=None,
    )
    return data


# ---------- 财务 ----------
@app.get("/fundamentals", response_model=dict)
async def api_fundamentals(
    request: Request,
    symbol: str = Query(..., description="标的代码，如 AAPL"),
    api_key: str = Depends(require_api_key),
):
    """获取财务数据；请求头需带 API Key。"""
    symbol = symbol.strip().upper()
    data = get_fundamentals(symbol)
    if data is None:
        data = await ensure_fundamentals(symbol)
    log_data_request(
        api_key=api_key,
        method=request.method,
        path=request.url.path,
        query=dict(request.query_params),
        response_rows=1 if data else 0,
        response_size_bytes=None,
    )
    return data


# ---------- 分红 ----------
@app.get("/dividends", response_model=list)
async def api_dividends(
    request: Request,
    symbol: str = Query(..., description="标的代码，如 AAPL"),
    api_key: str = Depends(require_api_key),
):
    """获取分红数据；请求头需带 API Key。"""
    symbol = symbol.strip().upper()
    await ensure_dividends(symbol)
    data = get_dividends(symbol)
    log_data_request(
        api_key=api_key,
        method=request.method,
        path=request.url.path,
        query=dict(request.query_params),
        response_rows=len(data),
        response_size_bytes=None,
    )
    return data


# ---------- 期权 ----------
@app.get("/options", response_model=dict)
async def api_options(
    request: Request,
    symbol: str = Query(..., description="标的代码，如 AAPL"),
    use_cache: bool = Query(True, description="是否使用短期缓存"),
    api_key: str = Depends(require_api_key),
):
    """获取期权链；请求头需带 API Key。"""
    data = await get_options(symbol, use_cache=use_cache)
    log_data_request(
        api_key=api_key,
        method=request.method,
        path=request.url.path,
        query=dict(request.query_params),
        response_rows=None,
        response_size_bytes=None,
    )
    return data


# ---------- 资产类别 ----------
@app.get("/asset", response_model=list | dict)
async def api_asset(
    request: Request,
    type: str = Query(..., description="asset type: crypto, index, stock, etf 等"),
    symbol: str = Query(..., description="标的代码"),
    start: str | None = Query(None, description="开始日期（价格时必填）"),
    end: str | None = Query(None, description="结束日期（价格时必填）"),
    api_key: str = Depends(require_api_key),
):
    """按资产类型获取数据；请求头需带 API Key。"""
    if start and end:
        await ensure_price_data(symbol, start, end)
        data = get_price(symbol, start, end)
        log_data_request(
            api_key=api_key,
            method=request.method,
            path=request.url.path,
            query=dict(request.query_params),
            response_rows=len(data) if isinstance(data, list) else None,
            response_size_bytes=None,
        )
        return data
    data = get_fundamentals(symbol) or {}
    log_data_request(
        api_key=api_key,
        method=request.method,
        path=request.url.path,
        query=dict(request.query_params),
        response_rows=1 if data else 0,
        response_size_bytes=None,
    )
    return data


@app.get("/")
async def root():
    return {
        "service": "Quant DataHub",
        "docs": "/docs",
        "auth": "数据接口需在请求头携带 API Key（Authorization: Bearer <key> 或 X-API-Key: <key>）",
        "endpoints": {
            "manage": ["POST /api-keys（创建）", "DELETE /api-keys（删除，body: {api_key}）"],
            "data": ["/price", "/fundamentals", "/dividends", "/options", "/asset"],
        },
        "limits": {
            "max_symbols_per_request": MAX_SYMBOLS_PER_REQUEST,
            "max_years_range": MAX_YEARS_RANGE,
        },
    }
