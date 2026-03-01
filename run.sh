#!/usr/bin/env bash
# 在已创建并激活虚拟环境后，安装依赖并启动服务（可选参数：端口号，默认 8000）
set -e
cd "$(dirname "$0")"
PORT="${1:-8000}"
if [[ -z "$VIRTUAL_ENV" ]]; then
  echo "请先激活虚拟环境，例如: source .venv/bin/activate"
  exit 1
fi
pip install -q -r requirements.txt
exec uvicorn main:app --workers 4 --host 0.0.0.0 --port "$PORT"
