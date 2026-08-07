# Alpaca Trading System — Human Guide

## What This Is

A Python backtesting engine that tests stock and crypto trading strategies using technical indicators (RSI, MACD, Bollinger Bands, etc.) combined with a **genetic algorithm** that automatically finds the best threshold combinations over time.

Think of it like this: instead of manually tuning "is RSI above 70 good or bad?", you let the computer evolve those answers over hundreds of generations.

**Data source:** Alpaca Markets API
**Language:** Python 3.12
**Venv:** `.venv/`

---

## Quick Start

```bash
# Activate the virtual environment
source .venv/bin/activate

# Run everything (see "Commands" below for what that actually does)
python main.py
```

---

## Commands Cheat Sheet

```bash
# ── Genetic Algorithm (evolve thresholds over generations) ──
python main.py                          # defaults to XOM, genetic-test mode
python main.py genetic-test AAPL        # evolve for Apple
python main.py genetic-test "BTC/USD"   # evolve for Bitcoin

# ── Forward Test (run the best specimen against fresh data) ──
python main.py forward-test AAPL        # test top performer on recent data

# ── Paper Trade (live simulated trading via WebSocket) ──
python main.py paper-trade AAPL         # real-time paper trading

# ── One-off functions ──
python -c "import genetic_testing; genetic_testing.population_genesis(200)"
```

**How the symbol detection works:** If the symbol contains `/` (like `BTC/USD`), it's treated as crypto. Otherwise it's a stock.

---

## How It All Fits Together

```
main.py              ← Entry point. Decides what to do (GA, forward-test, paper-trade)
    │
    ├── population_test()          ← Runs one generation of the genetic algorithm
    │       │
    │       ├── get_stock_bars_once() / get_crypto_bars_once()
    │       │   └── Fetches market data ONCE, then fans out to 200 parallel workers
    │       │
    │       └── trade.trade_evaluation() × 200 workers
    │               │
    │               ├── compute_signals()    ← Calculates indicators + scores
    │               │       └── calculations.py  ← Raw indicator math
    │               │
    │               └── execute_trades()     ← Buys/sells based on signals
    │                       └── backtest_trade()  ← Actually records the trade
    │
    ├── test_top_dog()           ← Runs the best specimen from the last generation
    └── stock_data_handler()     ← WebSocket callback for live paper trading


config.py              ← All the knobs and dials (thresholds, balance, symbols, etc.)
trade.py               ← Scoring logic + trade execution + CSV recording
calculations.py        ← Pure indicator math (RSI, MACD, BB, ATR, EMAs, volume)
genetic_testing.py     ← GA: chromosomes, mutation, crossover, fitness, elitism
paper_trade.py         ← Standalone paper trading module (less used than main.py's built-in)
```

---

## The Scoring System (How Trades Get Decisions)

Every bar of price data gets evaluated on **4 components** that combine into a single `trade_score`:

| Component | What It Measures | Weight |
|-----------|-----------------|--------|
| **Trend Score** (-2 to +2) | Where are the EMAs? Strong uptrend, ranging, strong downtrend? | 1x |
| **RSI Score** (-4 to +4) | Is RSI overbought/oversold? Depends on trend context | 1x |
| **Volatility Score** (~-4 to +4) | Bollinger Bands position + bandwidth + ATR + MACD crosses | 0.5x |
| **Volume Score** (-1 to +1) | Is volume above or below the 20-period average? | 1x |

```
trade_score = trend + rsi + (volatility * 0.5) + volume
```

Then it maps to an action:

| Score Range | Action | What Happens |
|-------------|--------|--------------|
| >= `strong_buy` (1.5–5.0) | **STRONG BUY** | Opens a position |
| >= `buy` (0.5–3.0) | BUY | Informational only |
| <= `strong_sell` (-5.0 to -1.5) | **STRONG SELL** | Closes a position |
| <= `sell` (-2.0 to -0.5) | SELL | Informational only |
| in between | HOLD | Do nothing |

**Auto exit:** If a trade hits your `stop_loss` (1% by default) or `take_profit` (2% by default), it closes automatically regardless of the signal.

**Slippage:** Buys are priced at `price * 1.003` (0.3% slippage), sells at `price * 0.997`.

---

## The Genetic Algorithm (How It Gets Smarter)

### The Big Picture

1. Start with **200 random specimens** (each is a unique set of threshold values)
2. Run each through a backtest → get a `fitness_score`
3. Keep the **top 10%** unchanged (elitism)
4. Breed the rest: pick two good parents → crossover their genes → mutate a bit → make 2 children
5. Repeat for up to **250 generations**

### Fitness Score Formula

```
fitness = 100 × (0.60 × profit + 0.30 × profit_factor + 0.10 × win_rate)
```

Each component is squished to [-1, +1]:
- **Profit:** `tanh(profit / 1000)` — rewards profit but with diminishing returns
- **Profit factor:** `log(profit_factor) / log(3.0)` — ratio of gross wins to gross losses
- **Win rate:** `(win_rate - 50) / 50` — 50% win rate = neutral, 100% = +1, 0% = -1

### Diversity Tracking

Each generation also tracks **population diversity** (how different specimens are from each other). If diversity drops too low, the population is converging too fast and might miss better solutions. This is plotted in the 4th subplot of fitness graphs.

### Fallback Behavior

If fewer than 20 specimens beat the average fitness, it relaxes the threshold to `fitness_score > -10` so there are always enough parents to breed from.

---

## Config — The Knobs You'll Actually Touch

All in `config.py`. Here are the ones you'll care about:

```python
# What to trade
stock_symbol = "XOM"              # Change this for different stocks
crypto_symbol = "ETH/USD"         # Change this for different crypto

# When to look
start_year, start_month, start_day = 2025, 10, 1
end_year, end_month, end_day = 2025, 12, 1

# Money stuff
balance = 2000                    # Starting backtest balance
shares_purchase_qty = 100         # Shares per trade
risk_per_trade_pct = 0.20         # Risk 20% of balance per trade
slippage_pct = 0.003              # 0.3% slippage
take_profit = 0.02                # 2% take profit
stop_loss = 0.01                  # 1% stop loss

# GA settings
max_generations = 250             # Max generations to evolve
max_population = 200              # Specimens per generation
MAX_THREADS = 200                 # Parallel backtest workers
max_active_trades = 10            # Max concurrent open trades

# Timeframe
timeframe = TimeFrame.Minute      # 1-minute bars
```

### Indicator Thresholds (What the GA Evolves)

These are at the bottom of `config.py` in the `indicator_thresholds` dict. Key ones:

- **RSI thresholds** — `rsi_ob_uptrend`, `rsi_os_downtrend`, etc. (overbought/oversold per trend context)
- **Bollinger Band thresholds** — `bb_touch_upper`, `bb_approach_lower`, `bb_bw_squeeze`, `bb_bw_surge`
- **Score boundaries** — `strong_buy`, `buy`, `strong_sell`, `sell` (the trade_score cutoffs)
- **Trend thresholds** — `ret_1d_strong`, `ret_3d_mild`, `ema_deviation`

The GA ranges are in `genetic_testing.py` → `GA_RANGES` dict. Each gene has a min/max that mutation won't exceed.

---

## File Structure (The Important Parts)

```
alpaca/
├── main.py                    # Entry point
├── config.py                  # All settings
├── trade.py                   # Scoring + execution + CSV output
├── calculations.py            # Indicator math
├── genetic_testing.py         # GA logic
├── paper_trade.py             # Standalone paper trading
│
├── populations/
│   ├── genesis.json           # Initial random population
│   ├── generations/           # Active evolution data
│   │   └── 15m-GEVO/          # One dir per {timeframe}-{symbol}
│   │       ├── generation-0.json
│   │       ├── generation-1.json
│   │       ├── ...
│   │       ├── 15m-GEVO-specimen-trials-generation-0.csv
│   │       ├── top_dog.json   # Best specimen from last gen
│   │       └── gen_0_top_contender.json
│   ├── generations-bak/       # Backed-up generations
│   └── generations-pre-slippage/  # Old runs before slippage was added
│
├── img/                       # Fitness graph PNGs (one per symbol)
├── logs/                      # Backtest log files (currently empty)
└── trading_signals*.md        # Strategy docs
```

**Generation directory naming:** `{timeframe}-{SYMBOL}` — e.g., `15m-GEVO`, `1m-PLUG`, `1m-XRP_USD`

---

## Paper Trading (Live Mode)

The `paper-trade` command connects to Alpaca's WebSocket for real-time bar data:

- Aggregates trades into **15-minute bars** in real-time
- Checks market hours (9:30 AM – 4:00 PM ET, Mon-Fri) for stocks
- Uses a **hardcoded threshold dict** in `main.py` (lines 550-583) — not the evolved one
- Submits actual paper orders via Alpaca API with market orders, take-profit, and stop-loss

---

## Known Issues & Gotchas

1. **Duplicate imports** — `main.py` imports `genetic_testing`, `datetime`, `sys` twice. `trade.py` imports `config` twice. Not broken, just messy.

2. **`OptionHistoricalDataClient`** — imported in `main.py` and `trade.py` but never used.

3. **`graph()` function** — has a bug where it overwrites plotted points in a loop and calls `plt.show()` inside the loop. Mostly unused anyway.

4. **CSV columns change** — `flatten_thresholds()` generates column headers dynamically from the threshold dict. If you change the threshold structure, old CSVs will have different columns.

5. **State isolation** — each GA specimen gets a fresh `TradingState()` via `new_config()`. This works because `population_test()` calls it per-specimen before submitting to the thread pool.

6. **Thread safety** — CSV writes in `record_specimen_run()` use `_specimen_lock`. Other shared state (like `state.trade_ledger`) is per-specimen so no contention there.

7. **Genesis path** — was `population/genesis.json` (singular), now fixed to `populations/genesis.json` (plural).

---

## Workflow Examples

### Evolve a New Symbol

```bash
# 1. Make sure genesis population exists
python -c "import genetic_testing; genetic_testing.population_genesis(200)"

# 2. Run GA evolution (will reuse genesis if it exists)
python main.py genetic-test TSLA

# 3. Wait... this runs up to 250 generations, each with 200 parallel backtests
#    Check progress in populations/generations/15m-TSLA/

# 4. When done, check the fitness graph
#    img/TSLA.png has 4 subplots: individual scores, avg fitness, avg profit, diversity

# 5. Test the best specimen on recent data
python main.py forward-test TSLA
```

### Tweak Thresholds Manually

Edit the values at the bottom of `config.py` in `indicator_thresholds`, then run:

```bash
python main.py backtest XOM
```

This runs a single backtest with your manual thresholds and prints a colored summary.

### Run Multiple Symbols in Parallel

Use the provided scripts:

```bash
bash run_symbols.sh           # runs symbols sequentially
bash run_tickers_parallel.sh  # runs tickers in parallel
```

---

## Strategy Docs

For the original strategy design and proposed improvements, see:
- `trading_signals.md` — Original strategy documentation
- `trading_signals_revised.md` — Updated with bug fixes, weighted scoring, ADX, ATR-based sizing, and 5 concrete strategies (A–E)
