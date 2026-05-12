# AGENTS.md — t0-monitor

Instructions for AI coding agents working on this project.

## Project identity

A-share (China stock market) T+0 intraday trading signal monitor. Real-time 3-second polling via Tencent stock API, multi-layer signal engine with quality scoring pipeline.

## Environment

- Python 3.11+
- Dependencies: `pyyaml` (see requirements.txt)
- Virtual env: `venv/` (create with `python -m venv venv && pip install -r requirements.txt`)
- Configuration: copy `config.example.yaml` → `config.yaml` and customize
- Output: `signals.jsonl` (JSONL, one signal per line)
- External API: Tencent stock quote `http://qt.gtimg.cn/q=sh603929`

## Run commands

```bash
./venv/bin/python main.py --mode file        # production daemon
./venv/bin/python main.py --dry-run           # import check only
./venv/bin/python -m pytest tests/ -v         # 79 tests (must all pass)
./venv/bin/python -c "from engine.signal_engine import SignalEngine; print('OK')"
```

## Architecture (v3.0)

```
Signal Pipeline:
  QuoteFetcher → [Detectors×4] → BlacklistFilter → SignalScorer(0-100)
               → ScoreFilter(≥30) → SignalMerger(dedup) → SignalGate(quality) → output

Source tree:
  engine/
    signal_engine.py          # Main pipeline orchestrator
    price_levels.py           # Hard rules (add/stop/take-profit) with EdgeTrigger
    technicals.py             # Legacy technical indicators (noise, blacklisted)
    t_patterns.py             # Facade delegating to sub-detectors + classic dip/surge/gap
    detectors/
      vwap_detector.py        # VWAP deviation + break signals
      volume_detector.py      # Volume ratio signals (dry_stop, surge_confirm)
      orderbook_detector.py   # Order book imbalance + big order detection
      flow_detector.py        # Fund flow (outer/inner volume, weibi divergence)
      market_context.py       # Market regime pre-filter (block_long/block_short)
    scoring/
      signal_scorer.py        # 5-factor weighted scoring (base×resonance×market×time×vol)
    merging/
      signal_merger.py        # Dedup redundant pairs (same stock, 10s window)
      signal_gate.py          # Quality gate (90s interval, 3/hr, 20/day caps)
  data/
    quote_fetcher.py          # Tencent API client with FIELD_MAP
    index_fetcher.py          # Market index fetcher
  utils/
    cooldown.py               # SignalCooldown + DynamicCooldown
    edge_trigger.py           # State machine: only fire on False→True transition
    trading_calendar.py       # A-share trading hours detection
  output/
    adapters.py               # stdout / file / silent output modes

Tests: 79 (52 legacy + 27 for v3.0 modules)
```

## Code conventions

1. **All detectors implement `detect(quote, history) → list[dict]`** interface
2. **Signal dict format**: `{ts, stock, name, signal, level, price, msg}`
3. **Scored signal adds**: `{score, score_detail: {base, resonance, market_align, time_weight, vol_price}, direction: "long"|"short"}`
4. **Config access**: All thresholds from `config.yaml` → `signals:` section or dedicated sections (scoring, gate, etc.)
5. **Cooldown**: Pass cooldown instance to all detectors; call `can_fire(key, price)` before emitting
6. **FIELD_MAP**: Index offsets in `data/quote_fetcher.py` are 0-based `parts[]` from Tencent API
7. **Venv python always**: `./venv/bin/python`, never bare `python`

## Testing

- `pytest` with test classes, no fixtures file
- Helper: `make_quote(**kwargs)` in test_t_patterns.py for constructing mock quotes
- Helper: `make_history(count, ...)` for constructing price/volume history
- New tests go in `tests/` with `test_<module>.py` naming
- Run before commit: `./venv/bin/python -m pytest tests/ -v`

## Key design decisions (do NOT revert)

- `stop_loss` does NOT use EdgeTrigger (must fire continuously)
- `add_zone` and `take_profit` use EdgeTrigger (fire once on entry, not every tick)
- `ma_touch_*` signals are filtered by prefix match in blacklist
- Opening 30min VWAP filter is configurable (default 0 = disabled for backward compat)
- `DynamicCooldown` supersedes `SignalCooldown` in SignalEngine but both coexist
