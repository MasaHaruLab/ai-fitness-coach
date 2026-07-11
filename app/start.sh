#!/bin/bash
# 手机教练服务
# 用法: app/start.sh          前台跑
#       app/start.sh bg      后台常驻(日志 data/app-server.log)
cd "$(dirname "$0")/.."
PY="${COACH_PY:-app/.venv/bin/python}"
[ -x "$PY" ] || PY=python3
if [ "${1:-}" = "bg" ]; then
  mkdir -p data
  nohup "$PY" app/server.py >> data/app-server.log 2>&1 &
  echo "已后台启动 (pid $!),日志 data/app-server.log"
else
  exec "$PY" app/server.py
fi
