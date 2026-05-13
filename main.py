#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import datetime
import logging
import os
import signal
import subprocess
import sys
import time

import yaml

from config_validation import validate_config
from data.quote_fetcher import filter_valid_quotes
from engine.signal_engine import SignalEngine
from output.adapters import enrich_signal, output_signals
from risk_manager import RiskManager
from signal_state_store import SignalStateStore
from utils.trading_calendar import is_trading_hours, next_trading_session_start

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

_running = True


def _handle_signal(signum, frame):
    global _running
    _running = False


def load_config(path: str = "config.yaml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return validate_config(yaml.safe_load(f))


def _audit_signal(state_store: SignalStateStore | None, event_type: str, signal: dict, extra: dict | None = None) -> None:
    if state_store is None:
        return
    payload = {
        "signal_id": signal.get("signal_id"),
        "stock": signal.get("stock"),
        "signal": signal.get("signal"),
        "direction": signal.get("direction"),
    }
    if extra:
        payload.update(extra)
    state_store.append_audit(event_type, payload)


def run_monitor_cycle(
    engine: SignalEngine,
    config: dict,
    mode: str,
    file_path: str,
    risk_manager: RiskManager | None = None,
    state_store: SignalStateStore | None = None,
) -> int:
    risk_manager = risk_manager or RiskManager(config)
    state_store = state_store or SignalStateStore.from_config(config)

    quotes = engine.fetcher.fetch_all()
    if not quotes:
        logger.warning("行情采集失败或为空，等待下次轮询")
        return 0

    valid_quotes = filter_valid_quotes(quotes, config=config)
    if not valid_quotes:
        logger.warning("无有效行情，跳过本轮信号计算")
        return 0

    signals = engine.process(valid_quotes)
    approved_signals: list[dict] = []
    for signal in signals:
        enriched = enrich_signal(signal)
        _audit_signal(state_store, "generated", enriched)

        signal_id = enriched["signal_id"]
        if state_store.has_seen(signal_id):
            _audit_signal(state_store, "duplicate", enriched)
            continue

        risk_metadata = risk_manager.assess(enriched, state_store.daily_counts())
        enriched.update(risk_metadata)
        if risk_metadata["risk_status"] == "blocked":
            _audit_signal(state_store, "risk_blocked", enriched, risk_metadata)
            continue

        approved_signals.append(enriched)

    persisted_count = 0
    if approved_signals:
        output_results = output_signals(approved_signals, mode, file_path) or []
        for signal, result in zip(approved_signals, output_results):
            state_store.append_audit("output_result", result)
            if result.get("status") in {"sent", "skipped"}:
                state_store.mark_seen(signal["signal_id"])
                state_store.record_approved(signal)
                persisted_count += 1
    return persisted_count


def main():
    parser = argparse.ArgumentParser(description="t0-monitor 做T盯盘程序")
    parser.add_argument("--mode", choices=["stdout", "file", "silent"], default=None)
    parser.add_argument("--dry-run", action="store_true", help="只打印状态，不启动监控")
    args = parser.parse_args()

    config = load_config()
    mode = args.mode or config.get("output", {}).get("mode", "file")
    file_path = config.get("output", {}).get("file_path", "signals.jsonl")
    poll_interval = config.get("monitor", {}).get("poll_interval", 3)
    max_consecutive_errors = config.get("monitor", {}).get("max_consecutive_errors", 5)

    engine = SignalEngine(config)
    risk_manager = RiskManager(config)
    state_store = SignalStateStore.from_config(config)
    status = engine.get_status()
    stocks_str = ", ".join(status["stocks_monitored"])
    logger.info(
        "t0-monitor 启动 | 监控: %s | 模式: %s | 轮询间隔: %ds",
        stocks_str, mode, poll_interval,
    )

    if args.dry_run:
        logger.info("dry-run 模式，退出")
        return

    # ━━━ 启动自检：杀旧进程 + 字段验证 ━━━
    health_script = os.path.join(os.path.dirname(__file__), "scripts", "health_check.py")
    if os.path.exists(health_script):
        result = subprocess.run(
            [sys.executable, health_script],
            capture_output=True, text=True, timeout=30,
            cwd=os.path.dirname(__file__),
        )
        for line in result.stdout.splitlines():
            logger.info("[自检] %s", line)
        if result.returncode != 0:
            logger.error("⛔ 自检失败，拒绝启动")
            sys.exit(1)
        logger.info("✅ 自检通过，开始监控")

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    consecutive_errors = 0

    while _running:
        loop_start = time.time()

        if not is_trading_hours(config=config):
            next_start = next_trading_session_start(config=config)
            if next_start:
                sleep_secs = (next_start - datetime.datetime.now()).total_seconds()
                logger.info("非交易时段，休眠至 %s", next_start.strftime("%Y-%m-%d %H:%M:%S"))
                while _running and sleep_secs > 0:
                    time.sleep(min(sleep_secs, 60))
                    sleep_secs = (next_start - datetime.datetime.now()).total_seconds()
                continue
            time.sleep(60)
            continue

        try:
            run_monitor_cycle(engine, config, mode, file_path, risk_manager, state_store)
            consecutive_errors = 0
        except Exception as e:
            consecutive_errors += 1
            logger.exception("监控轮次异常 (%d/%d): %s", consecutive_errors, max_consecutive_errors, e)
            if consecutive_errors >= max_consecutive_errors:
                logger.error("连续异常达到上限，fail closed 退出")
                break

        elapsed = time.time() - loop_start
        time.sleep(max(0, poll_interval - elapsed))

    logger.info("t0-monitor 正常退出")


if __name__ == "__main__":
    main()
