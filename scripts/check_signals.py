#!/usr/bin/env python3
"""读取 t0-monitor 最近产生的信号，输出给 Hermes 解读。"""
import json
import os
import sys
from datetime import datetime, timedelta

SIGNALS_FILE = os.path.expanduser("~/t0-monitor/signals.jsonl")
LOOKBACK_MINUTES = 10  # 回溯窗口

def main():
    if not os.path.exists(SIGNALS_FILE):
        print("暂无信号文件")
        return

    cutoff = datetime.now() - timedelta(minutes=LOOKBACK_MINUTES)
    recent = []

    with open(SIGNALS_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                sig = json.loads(line)
                ts = datetime.strptime(sig["ts"], "%Y-%m-%d %H:%M:%S")
                if ts >= cutoff:
                    recent.append(sig)
            except (json.JSONDecodeError, KeyError, ValueError):
                continue

    if not recent:
        return  # 无新信号，静默

    print(f"📡 最近 {LOOKBACK_MINUTES} 分钟内产生 {len(recent)} 条信号：\n")
    for sig in recent:
        level_emoji = {"critical": "🚨", "high": "🔴", "medium": "🟡", "low": "🟢"}
        emoji = level_emoji.get(sig.get("level", ""), "📊")
        print(f"{emoji} [{sig['ts']}] {sig.get('name','?')}({sig.get('stock','?')})")
        print(f"   信号: {sig.get('signal','?')} | 现价: {sig.get('price','?')} | 级别: {sig.get('level','?')}")
        print(f"   {sig.get('msg','')}")
        print()

if __name__ == "__main__":
    main()
