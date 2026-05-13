#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import logging
import os
from collections import deque
from datetime import datetime

logger = logging.getLogger(__name__)

_RECENT_SIGNAL_IDS = set()
_RECENT_SIGNAL_ID_ORDER = deque(maxlen=2048)


def _remember_signal_id(signal_id: str) -> bool:
    if signal_id in _RECENT_SIGNAL_IDS:
        return False
    if len(_RECENT_SIGNAL_ID_ORDER) == _RECENT_SIGNAL_ID_ORDER.maxlen:
        old_signal_id = _RECENT_SIGNAL_ID_ORDER.popleft()
        _RECENT_SIGNAL_IDS.discard(old_signal_id)
    _RECENT_SIGNAL_ID_ORDER.append(signal_id)
    _RECENT_SIGNAL_IDS.add(signal_id)
    return True


def _stable_signal_id(signal: dict) -> str:
    parts = [
        str(signal.get("ts", "")),
        str(signal.get("stock", "")),
        str(signal.get("signal", "")),
        str(signal.get("level", "")),
        str(signal.get("price", "")),
    ]
    return "|".join(parts)


def enrich_signal(signal: dict, emitted_at: str | None = None) -> dict:
    enriched = dict(signal)
    enriched.setdefault("signal_id", _stable_signal_id(enriched))
    enriched.setdefault("emitted_at", emitted_at or datetime.now().isoformat(timespec="seconds"))
    return enriched


def _result_record(signal_id: str, mode: str, status: str, error: str | None = None) -> dict:
    return {"signal_id": signal_id, "mode": mode, "status": status, "error": error}


def output_signals(signals: list[dict], mode: str, file_path: str = None) -> list[dict]:
    results: list[dict] = []
    if mode == "silent":
        # Silent mode intentionally preserves the historical no-output behavior.
        for signal in signals:
            enriched = enrich_signal(signal)
            results.append(_result_record(enriched["signal_id"], mode, "skipped"))
        return results

    for signal in signals:
        enriched = enrich_signal(signal)
        signal_id = enriched["signal_id"]
        if mode == "stdout":
            line = json.dumps(enriched, ensure_ascii=False)
            print(line, flush=True)
            results.append(_result_record(signal_id, mode, "sent"))
        elif mode == "file":
            if not _remember_signal_id(signal_id):
                results.append(_result_record(signal_id, mode, "deduped"))
                continue
            try:
                directory = os.path.dirname(os.path.abspath(file_path))
                if directory:
                    os.makedirs(directory, exist_ok=True)
                line = json.dumps(enriched, ensure_ascii=False)
                with open(file_path, "a", encoding="utf-8") as f:
                    f.write(line + "\n")
                results.append(_result_record(signal_id, mode, "sent"))
            except Exception as e:
                logger.error("写入信号文件失败: %s", e)
                results.append(_result_record(signal_id, mode, "failed", str(e)))
        else:
            results.append(_result_record(signal_id, mode, "failed", f"unsupported mode: {mode}"))
    return results
