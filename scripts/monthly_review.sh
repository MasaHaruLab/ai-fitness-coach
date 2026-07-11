#!/bin/bash
# 月度归因复盘:跑归因分析 + 出可视化月报 → reports/YYYY-MM.html
# 用法: scripts/monthly_review.sh [YYYY-MM]  (默认当月)
# 需要 Tier 1/2:设 GARMIN_ATTR_REPO 指向 garmin-sleep-attribution 仓。
set -euo pipefail

ATTR="${GARMIN_ATTR_REPO:-}"
if [ -z "$ATTR" ] || [ ! -d "$ATTR" ]; then
  echo "未配置 GARMIN_ATTR_REPO(或路径不存在),月度归因需要 Tier 1/2 数据源。" >&2
  echo "见 README「Tier 1: Garmin」一节。" >&2
  exit 1
fi
ATTR="${ATTR/#\~/$HOME}"
COACH="$(cd "$(dirname "$0")/.." && pwd)"
MONTH=${1:-$(date +%Y-%m)}
PY="$ATTR/.venv/bin/python"; [ -x "$PY" ] || PY=python3

mkdir -p "$COACH/reports"
cd "$ATTR"
"$PY" scripts/analyze.py | tee "$COACH/reports/$MONTH-归因结论.txt"
"$PY" scripts/build_report.py
cp "$ATTR/reports/report.html" "$COACH/reports/$MONTH.html"
echo "月报: $COACH/reports/$MONTH.html"
