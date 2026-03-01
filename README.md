# Quant DataHub

## 项目简介

Quant DataHub 是一个用于量化投资的数据中台服务。

**目标：**

- 支持多资产数据访问
- 支持按需下载
- 支持自动增量更新
- 支持 50+ 学生并发访问
- 本地缓存所有已请求数据
- 不重复下载
- 不依赖实时外网请求

**适用于：**

- 量化投资课程
- 多资产策略实验
- 数据工程教学
- 文科背景学生学习数据驱动决策

---

## 安装与运行（逐步操作）

以下步骤在 Linux / macOS 下执行；Windows 用户可使用 Git Bash 或 WSL。

### 第一步：创建 Python 环境

要求 **Python 3.10 及以上**。推荐使用项目内虚拟环境，避免与系统 Python 冲突。

在项目根目录 `quant-datahub` 下执行：

```bash
# 进入项目目录（若尚未进入）
cd quant-datahub

# 创建虚拟环境（二选一）

# 方式 A：使用 venv（Python 自带）
python3 -m venv .venv

# 方式 B：使用 conda
# conda create -n quant-datahub python=3.10 -y
# conda activate quant-datahub
```

激活虚拟环境：

```bash
# 若使用 venv
source .venv/bin/activate   # Linux / macOS
# .venv\Scripts\activate   # Windows

# 若使用 conda，已在上一步 activate
```

确认 Python 版本：

```bash
python --version   # 应显示 3.10 或更高
```

### 第二步：安装依赖

在**已激活**的虚拟环境中执行：

```bash
pip install -r requirements.txt
```

如需升级 pip 再安装（可选）：

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 第三步：运行项目

在项目根目录、虚拟环境已激活的前提下执行：

```bash
uvicorn main:app --workers 4 --host 0.0.0.0 --port 8000
```

- `--workers 4`：4 个进程，适合约 50 并发。
- `--host 0.0.0.0`：允许本机以外访问。
- `--port 8000`：服务端口，可改为其他未占用端口。

启动成功后：

- 浏览器访问：<http://127.0.0.1:8000>
- API 文档：<http://127.0.0.1:8000/docs>

### 一键脚本（可选）

已创建虚拟环境且只需「安装依赖 + 启动」时，可执行：

```bash
# 激活环境后
source .venv/bin/activate
./run.sh          # 默认端口 8000
./run.sh 9000     # 指定端口 9000
```

或手动一条命令：

```bash
source .venv/bin/activate
pip install -r requirements.txt && uvicorn main:app --workers 4 --host 0.0.0.0 --port 8000
```

---

## 配置文件

项目根目录下的 **`config.json`** 用于调整限制规则等，修改后需重启服务生效。

```json
{
  "limits": {
    "max_symbols_per_request": 5,
    "max_years_range": 10
  },
  "api_key": {
    "prefix": "qdh_",
    "key_byte_length": 32
  }
}
```

- `max_symbols_per_request`：单次请求最多标的数量。
- `max_years_range`：价格查询允许的最大时间跨度（年）。
- `api_key.prefix` / `key_byte_length`：生成新 API Key 时的前缀与随机长度。

---

## API Key 与鉴权

- **创建 Key**：`POST /api-keys`，无需鉴权，响应中返回新生成的 `api_key`，由调用方保存并下发给最终用户。
- **删除 Key**：`DELETE /api-keys`，请求体 `{"api_key": "qdh_xxx"}`，无需鉴权。
- **访问数据**：所有数据接口（`/price`、`/fundamentals`、`/dividends`、`/options`、`/asset`）必须在请求头中携带该 key，否则返回 401。

支持的请求头（二选一）：

- `Authorization: Bearer <api_key>`
- `X-API-Key: <api_key>`

示例（curl）：

```bash
# 创建 key
curl -X POST http://<服务地址>:8000/api-keys

# 用 key 请求价格数据
curl -H "Authorization: Bearer qdh_xxxx" "http://<服务地址>:8000/price?symbol=AAPL&start=2024-01-01&end=2024-12-31"
# 或
curl -H "X-API-Key: qdh_xxxx" "http://<服务地址>:8000/price?symbol=AAPL&start=2024-01-01&end=2024-12-31"

# 删除 key
curl -X DELETE http://<服务地址>:8000/api-keys -H "Content-Type: application/json" -d '{"api_key":"qdh_xxxx"}'
```

每次成功访问数据接口时，服务会在 **`logs/requests.jsonl`** 中追加一条日志（含 api_key、路径、查询参数、响应行数等），便于按用户统计请求与数据量。

---

```
客户端
    ↓
HTTPS API
    ↓
FastAPI 服务
    ↓
数据管理层
    ↓
本地数据仓库（Parquet + JSON）
    ↓
若数据不足 → yfinance 下载
```

---

## 支持数据类型

### 1. 价格数据（Price Data）

支持资产：股票（AAPL）、ETF（SPY）、指数（^GSPC）、外汇（EURUSD=X）、加密（BTC-USD）、商品期货（GC=F）。  
存储：Parquet，路径示例 `data/price/AAPL.parquet`。

### 2. 财务数据（Fundamentals）

年报/季报、资产负债表、利润表、现金流等，存为 JSON，路径示例 `data/fundamentals/AAPL.json`。

### 3. 分红与拆股

Parquet 存储，路径示例 `data/dividends/AAPL.parquet`。

### 4. 期权数据

按需下载，短期内存缓存，默认不长期落盘。

---

## API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `POST /api-keys` | POST | 创建 API Key，响应返回 `api_key` |
| `DELETE /api-keys` | DELETE | 删除 API Key，请求体 `{"api_key": "qdh_xxx"}` |
| `/price?symbol=...&start=...&end=...` | GET | 获取价格数据（请求头需带 API Key） |
| `/fundamentals?symbol=...` | GET | 获取财务数据（请求头需带 API Key） |
| `/dividends?symbol=...` | GET | 获取分红数据（请求头需带 API Key） |
| `/options?symbol=...` | GET | 获取期权链（请求头需带 API Key） |
| `/asset?type=...&symbol=...` | GET | 按资产类型统一入口（见下方说明与示例） |

### `/asset` 说明与示例

`/asset` 是**按资产类型的统一入口**：根据是否带 `start`、`end` 返回**价格**或**财务**数据，`type` 仅作标识（不参与后端逻辑），便于客户端按「股票 / 指数 / 加密货币」等分类调用。

| 用途 | 参数 | 返回 |
|------|------|------|
| 取**价格** | 必填 `type`、`symbol`、`start`、`end` | 与 `/price` 相同：`[{date, open, high, low, close, volume}, ...]` |
| 取**财务** | 必填 `type`、`symbol`，不填 `start`/`end` | 与 `/fundamentals` 相同：`{last_update, info, income_statement, ...}` |

**示例（请求头均需带 API Key）：**

```bash
# 加密货币价格（BTC-USD，2022 年）
curl -H "X-API-Key: qdh_xxx" "http://<服务>:8000/asset?type=crypto&symbol=BTC-USD&start=2022-01-01&end=2022-12-31"

# 指数价格（标普 500）
curl -H "X-API-Key: qdh_xxx" "http://<服务>:8000/asset?type=index&symbol=^GSPC&start=2024-01-01&end=2024-06-30"

# 股票财务（只填 type + symbol，不填日期）
curl -H "X-API-Key: qdh_xxx" "http://<服务>:8000/asset?type=stock&symbol=AAPL"
```

详见启动后的 **Swagger 文档**：<http://127.0.0.1:8000/docs>。

---

## 限制规则

- 单次最多查询 **5 只**标的（price 接口用逗号分隔多 symbol 时）。
- 价格区间默认最长 **10 年**。
- 禁止批量全市场、禁止分钟级数据。

---

## 数据目录结构

```
data/
    price/          # 价格 Parquet
    fundamentals/   # 财务 JSON
    dividends/      # 分红 Parquet
```

首次请求某标的时自动创建并下载，后续请求优先读本地并做增量更新。

---

## 技术栈

- Python 3.10+
- FastAPI
- Uvicorn
- Pandas / PyArrow
- yfinance
- APScheduler（可选扩展）

---

## 服务器建议

- 最低：2 核 CPU、4GB 内存、50GB SSD。
- 支持约 50 并发、日线多资产访问。

---

## 设计原则

- 不重复下载
- 不实时依赖 Yahoo
- 按需加载、增量更新
- 分类存储，价格与财务分离
