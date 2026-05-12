#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import logging

logger = logging.getLogger(__name__)


def output_signals(signals: list[dict], mode: str, file_path: str = None):
    if mode == "silent":
        return
    for s in signals:
        line = json.dumps(s, ensure_ascii=False)
        if mode == "stdout":
            print(line, flush=True)
        elif mode == "file":
            try:
                with open(file_path, "a", encoding="utf-8") as f:
                    f.write(line + "\n")
            except Exception as e:
                logger.error("写入信号文件失败: %s", e)
