#!/bin/bash
# t0-monitor 启动脚本
# 用法: bash scripts/start.sh

set -e

cd "$(dirname "$0")/.."
source venv/bin/activate

echo "🚀 启动 t0-monitor 做T盯盘..."
echo "   监控: 亚翔集成(sh603929) 立讯精密(sz002475)"
echo "   模式: 后台常驻，信号写入 signals.jsonl"
echo "   停止: kill \$(cat /tmp/t0-monitor.pid)"
echo ""

nohup python main.py > /tmp/t0-monitor.log 2>&1 &
echo $! > /tmp/t0-monitor.pid

echo "✅ 已启动 (PID: $(cat /tmp/t0-monitor.pid))"
echo "   日志: /tmp/t0-monitor.log"
echo "   信号: ~/t0-monitor/signals.jsonl"
