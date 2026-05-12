# t0-monitor 开发任务

请按照以下规范，在 `~/t0-monitor/` 目录下完成全部 Python 代码的编写。

## 项目定位

A 股做 T 盯盘程序，**只盯盘不交易**。交易时段（9:30-11:30, 13:00-15:00）后台常驻运行，每 3 秒轮询行情，发现信号即时输出到 `signals.jsonl`。

## 数据源

腾讯行情 API：`http://qt.gtimg.cn/q={exchange}{code}`
- 亚翔集成：`http://qt.gtimg.cn/q=sh603929`
- 立讯精密：`http://qt.gtimg.cn/q=sz002475`

响应格式（gbk 编码，`~` 分隔）：
```
v_sh603929="1~亚翔集成~603929~200.97~206.00~202.22~39610~...~-5.03~...~206.66~198.01~..."
```
关键字段索引：name[1], 现价[3], 昨收[4], 开盘[5], 成交量手[6], 涨跌额[31], 涨跌幅[32], 最高[33], 最低[34]

参考代码（已验证可用）：
```python
import urllib.request
url = f'http://qt.gtimg.cn/q=sh603929'
resp = urllib.request.urlopen(url, timeout=5).read().decode('gbk')
parts = resp.strip().split('~')
price = float(parts[3])  # 现价
```

## 配置文件

`config.yaml` 已存在，结构见该文件。所有模块读取配置走 `config.yaml`，不要硬编码。

## 文件结构（全部创建在 ~/t0-monitor/ 下）

```
~/t0-monitor/
├── main.py                 # 主入口：守护进程循环
├── config.yaml             # 已存在，不要改
├── config.example.yaml     # 配置模板（复制 config.yaml 去掉注释）
├── requirements.txt        # 已存在
├── README.md               # 使用说明
├── .gitignore
├── data/
│   └── quote_fetcher.py    # 行情采集模块
├── engine/
│   ├── __init__.py
│   ├── signal_engine.py    # 信号引擎总调度
│   ├── price_levels.py     # 硬规则：价位触发
│   └── technicals.py       # 软规则：技术指标触发
├── output/
│   └── adapters.py         # 输出适配器（file/stdout/silent）
├── utils/
│   ├── __init__.py
│   ├── trading_calendar.py # 交易日历 & 交易时段判断
│   └── cooldown.py         # 信号冷却管理器
└── tests/
    ├── __init__.py
    ├── test_signal_engine.py
    ├── test_price_levels.py
    ├── test_technicals.py
    └── test_trading_calendar.py
```

---

## 各模块详细要求

### 1. data/quote_fetcher.py — 行情采集

```python
class QuoteFetcher:
    def __init__(self, config: dict)
    def fetch(self, code: str, exchange: str) -> dict | None
        # 返回 {"code": "603929", "name": "亚翔集成", "price": 200.97, 
        #        "prev_close": 206.00, "open": 202.22, "high": 206.66, 
        #        "low": 198.01, "volume": 39610, "change_pct": -2.44,
        #        "change_amount": -5.03}
        # 网络错误或解析失败返回 None
    def fetch_all(self) -> list[dict]
        # 返回所有配置股票的行情列表
```

要求：
- 用 urllib（标准库），不新增依赖
- 超时 5 秒
- 重试 2 次（间隔 1 秒）
- gbk 解码
- 异常时返回 None，不崩溃

### 2. utils/trading_calendar.py — 交易日历

```python
def is_trading_day(date: datetime.date = None) -> bool
    # 简单版：周一到周五就是交易日
    # 后续可接入 chinese_calendar 判断节假日

def is_trading_hours(now: datetime.datetime = None, config: dict = None) -> bool
    # 判断当前是否在 9:30-11:30 或 13:00-15:00

def next_trading_session_start() -> datetime.datetime | None
    # 返回下一个交易时段开始时间（用于非交易时段休眠计算）
```

### 3. utils/cooldown.py — 冷却管理

```python
class SignalCooldown:
    def __init__(self, cooldown_seconds: int = 1800)
    def can_fire(self, signal_key: str, price: float) -> bool
        # signal_key 格式: "603929:add_zone" 或 "603929:volume_spike"
        # 返回是否允许触发（冷却期已过 且 价格变动超过 hysteresis 阈值）
    def record_fire(self, signal_key: str, price: float)
        # 记录本次触发时间和价格
```

要求：
- 内存级冷却（进程重启则冷却重置，这是预期行为——重启后重新评估）
- 同一 signal_key 30 分钟内不重复触发
- 价格在 hysteresis_pct（±0.5%）内反复穿越时不重复报警

### 4. engine/price_levels.py — 硬规则价位触发

```python
class PriceLevelChecker:
    def __init__(self, stocks_config: list, cooldown: SignalCooldown)
    def check(self, quote: dict) -> list[dict]
        # 返回触发的信号列表
```

**硬规则**（从 config.yaml stocks[].key_levels 读取，不要硬编码）：

| 股票 | 信号类型 | 触发条件 |
|------|---------|---------|
| 亚翔 | add_zone | 现价 ≤ add 价位 |
| 亚翔 | stop_loss | 现价 ≤ stop_loss 价位 |
| 亚翔 | take_profit_1 | 现价 ≥ take_profit[0] |
| 亚翔 | take_profit_2 | 现价 ≥ take_profit[1] |
| 亚翔 | take_profit_3 | 现价 ≥ take_profit[2] |
| 立讯 | stop_loss | 现价 ≤ stop_loss |
| 立讯 | take_profit_1 | 现价 ≥ take_profit[0] |
| 立讯 | take_profit_2 | 现价 ≥ take_profit[1] |

信号 dict 格式：
```python
{
    "ts": "2026-05-12 10:35:00",
    "stock": "603929",
    "name": "亚翔集成",
    "signal": "add_zone",
    "level": "high",    # high/medium/low
    "price": 194.80,
    "msg": "亚翔 现价194.80 进入加仓区(≤195)，距成本187.52浮盈3.9%"
}
```

level 分级：
- stop_loss → "critical"
- add_zone, take_profit_1 → "high"
- take_profit_2 → "medium"
- take_profit_3 → "low"

### 5. engine/technicals.py — 软规则技术信号

```python
class TechnicalChecker:
    def __init__(self, config: dict, cooldown: SignalCooldown)
    def check(self, quote: dict, history: list[dict]) -> list[dict]
        # history: 最近至少 20 个价格点 [{"ts": ..., "price": ...}, ...]
        # 返回触发信号列表
```

**软规则**（config 中 thresholds 从 signals 段读取）：

| 信号 | 条件 | level |
|------|------|-------|
| volume_spike | 量比 > volume_spike_ratio | medium |
| volume_dry | 量比 < volume_dry_ratio | low |
| intraday_drop | 当日涨跌幅 < intraday_drop_pct（-5%） | high |
| intraday_surge | 当日涨跌幅 > intraday_surge_pct（5%） | medium |
| ma_touch | 现价距离 MA5/MA10/MA20 ±ma_touch_band_pct 内 | low |
| ma_death_cross | MA5 下穿 MA10 | medium |

注意：
- MA 计算需要历史价格数组（从 QuoteFetcher 累计或从 efinance 获取历史 K 线）
- 量比 = 当前成交量 / 近期均量（从腾讯 API 或简单用历史平均）
- 如果历史数据不足 20 点，标记 `data_insufficient: true`，跳过计算

### 6. engine/signal_engine.py — 信号引擎总调度

```python
class SignalEngine:
    def __init__(self, config: dict)
    def process(self, quotes: list[dict]) -> list[dict]
        # 1. 对每只股票依次检查硬规则 + 软规则
        # 2. 收集所有触发信号
        # 3. 去重（同一 signal_key 冷却中跳过）
        # 4. 返回信号列表
    def get_status(self) -> dict
        # 返回引擎状态（当前持仓模拟、监控时长等）
```

### 7. output/adapters.py — 输出适配

```python
def output_signals(signals: list[dict], mode: str, file_path: str = None)
    # mode="stdout": print 到 stdout（用于 cron job）
    # mode="file": 追加写入 JSONL 文件
    # mode="silent": 不输出
```

JSONL 格式：每行一个 JSON 对象，`\n` 分隔。

### 8. main.py — 主入口

```python
# 用法：
#   python main.py                    # file 模式（默认），写 signals.jsonl
#   python main.py --mode stdout      # stdout 模式
#   python main.py --mode silent      # silent 模式
#   python main.py --dry-run          # 只打印状态，不启动监控

# 主循环：
# while True:
#   if not is_trading_hours():
#       sleep until next session start
#       continue
#   quotes = fetcher.fetch_all()
#   signals = engine.process(quotes)
#   output_signals(signals, mode, file_path)
#   sleep(poll_interval)
```

要求：
- 优雅处理 SIGINT/SIGTERM（Ctrl+C 退出不报错）
- 非交易时段打印 "非交易时段，休眠至 YYYY-MM-DD HH:MM:SS"
- 行情采集失败打印警告，不崩溃
- 启动时打印 "t0-monitor 启动 | 监控: 亚翔集成(sh603929), 立讯精密(sz002475) | 模式: file | 轮询间隔: 3s"

### 9. tests/ — 测试

```python
# test_trading_calendar.py
# - 测试交易日判断（周一到周五）
# - 测试交易时段判断（9:30-11:30, 13:00-15:00）
# - 测试非交易时段

# test_price_levels.py
# - 测试各种价位触发
# - 测试冷却去重
# - 测试止盈多档

# test_technicals.py
# - 测试量比计算
# - 测试均线计算
# - 测试 MA 死叉检测

# test_signal_engine.py
# - 端到端测试
# - 多信号同时触发
```

要求：pytest 标准格式，每个测试文件至少 3 个测试用例。

### 10. README.md — 使用说明

简短中文说明，包含：
- 项目简介
- 安装：`pip install -r requirements.txt`
- 配置：编辑 `config.yaml`
- 运行：`python main.py`（后台常驻）/ `python main.py --mode stdout`
- 输出：`signals.jsonl` 每行一个 JSON 信号
- 停止：Ctrl+C

### 11. .gitignore

```
__pycache__/
*.pyc
signals.jsonl
*.log
.env
venv/
```

---

## 关键约束

1. **只盯盘不交易**：程序中不能有任何券商 API 调用、下单、撤单代码
2. **不新增依赖**：只用 Python 3 标准库 + PyYAML（已在 requirements.txt）
3. **优雅降级**：任何网络错误、解析失败不崩溃，打印警告后继续
4. **非交易时段休眠**：不在交易时段不要疯狂轮询，休眠到下次开盘
5. **冷却去重**：同一信号 30 分钟内不重复推送
6. **所有 Python 文件加 shebang 和 encoding 声明**
7. **配置从 config.yaml 读取**，不硬编码任何价位
8. **代码风格**：中文注释，英文变量名，类型注解
