#!/usr/bin/env python3
"""t0-monitor long-running daemon with heartbeat output"""
import yaml, logging, time, sys, os

logging.basicConfig(
    level=logging.INFO, stream=sys.stdout,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger()
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(line_buffering=True)

os.chdir(os.path.dirname(os.path.abspath(__file__)))

with open('config.yaml') as f:
    config = yaml.safe_load(f)

from engine.signal_engine import SignalEngine
from output.adapters import output_signals
from utils.trading_calendar import is_trading_hours

engine = SignalEngine(config)
path = config.get("output", {}).get("file_path", "signals.jsonl")
stocks_str = ','.join(s['code'] for s in config['stocks'])

logger.info('t0-monitor daemon 上线 | 监控: %s | 轮询: 3s | PID: %d',
           stocks_str, os.getpid())

iteration = 0
try:
    while True:
        iteration += 1
        if not is_trading_hours(config=config):
            # 每 10 轮打印一次心跳，防止被误杀
            if iteration % 10 == 0:
                logger.info('💤 非交易时段休眠中')
            time.sleep(60)
            continue

        quotes = engine.fetcher.fetch_all()
        if quotes:
            signals = engine.process(quotes)
            if signals:
                output_signals(signals, 'file', path)
                # 只打印前 3 条，避免刷屏
                for s in signals[:3]:
                    sid = s.get('stock', '?') if isinstance(s, dict) else getattr(s, 'stock', '?')
                    sig = s.get('signal', '?') if isinstance(s, dict) else getattr(s, 'signal', '?')
                    price = s.get('price', 0) if isinstance(s, dict) else getattr(s, 'price', 0)
                    logger.info('📡 %s %s %.2f', sid, sig, price)

        # 每 10 轮输出心跳
        if iteration % 10 == 0:
            logger.info('💓 心跳 #%d', iteration)

        time.sleep(3)

except KeyboardInterrupt:
    logger.info('daemon 收到中断信号，退出')
except Exception as e:
    logger.error('daemon 异常退出: %s', e, exc_info=True)
