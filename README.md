# t0-monitor

Real-time intraday T+0 trading signal monitor for A-share (China) stock market.

**Key Feature**: Multi-layer signal detection → scoring → merging → gating pipeline that compresses 1000+ raw signals/day into 10-20 high-quality actionable signals.

## Architecture

```
QuoteFetcher (Tencent API) → Detectors × 4 → Blacklist → SignalScorer (0-100)
                            → SignalMerger (dedup) → SignalGate (quality) → output
```

### Signal Pipeline

| Stage | Module | Purpose |
|-------|--------|---------|
| Detect | `detectors/*` | VWAP, volume, order book, fund flow signals |
| Filter | `signal_engine.py` | Blacklist noise (MA touch, death cross, etc.) |
| Score | `scoring/signal_scorer.py` | Multi-factor: base × resonance × market × time × volume-price |
| Merge | `merging/signal_merger.py` | Dedup redundant pairs within 10s window |
| Gate | `merging/signal_gate.py` | Quality gate: min 90s interval, max 3/hr/stock, max 20/day |

### Scoring Formula

```
Score = base_score × resonance × market_alignment × time_weight × volume_price_alignment
```

- **base**: signal type inherent quality (45-95)
- **resonance**: same-direction signal count (1.0x-2.0x)
- **market**: alignment with index trend (0.3x-1.3x)
- **time**: session time weight (0.5x-1.2x)
- **volume-price**: volume-price confirmation (0.4x-1.5x)

## Quick Start

```bash
# Install
git clone https://github.com/yourusername/t0-monitor.git
cd t0-monitor
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# Configure
cp config.example.yaml config.yaml
# Edit config.yaml: add your stock codes and key levels

# Test
python -m pytest tests/ -v

# Run
python main.py --mode file
```

## Configuration

See `config.example.yaml` for all options. Key sections:

- `stocks[]`: monitored stocks with stop_loss / take_profit levels
- `signals`: detection thresholds (VWAP deviation, volume ratio, order book imbalance, etc.)
- `scoring`: signal quality scoring parameters
- `gate`: output rate limiting (interval, hourly quota, daily cap)
- `dynamic_cooldown`: adaptive cooldown per signal type

## Signal Types

### Hard rules (always actionable)
- `add_zone`: price enters planned add zone
- `stop_loss`: stop loss triggered
- `take_profit_N`: take profit level reached

### Scored signals (0-100 quality score)
- VWAP: `t_long_vwap_dip`, `t_short_vwap_surge`, `t_vwap_break_up/down`
- Volume: `t_volume_dry_stop`, `t_volume_surge_confirm`
- Order book: `t_bid_support`, `t_ask_pressure`, `t_big_bid`, `t_big_ask`
- Fund flow: `t_flow_in`, `t_flow_out`, `t_flow_divergence`
- Reversal: `t_long_dip`, `t_short_surge`, `t_long_gap_fill`, `t_short_gap_fade`

## Tests

```bash
python -m pytest tests/ -v    # 79 tests
```

## License

MIT
