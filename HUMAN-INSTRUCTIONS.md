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
trade.py               ← Scoring logic + trade execution + CSV recording + risk metrics
calculations.py        ← Pure indicator math (RSI, MACD, BB, ATR, EMAs, volume)
genetic_testing.py     ← GA: chromosomes, mutation, crossover, fitness, elitism
drawdown.py            ← Risk metrics: max drawdown, Calmar, Sortino, Sharpe, VaR, Ulcer Index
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

**Auto exit:** If a trade hits your `stop_loss` (10% by default) or `take_profit` (20% by default), it closes automatically regardless of the signal. Uses `stop_loss_mult` and `take_profit_mult` for ATR-adjusted exits.

**Slippage:** Buys are priced at `price * 1.003` (0.3% slippage), sells at `price * 0.997`.

**Dual equity curve:** The system tracks both **cash value** (cash only) and **portfolio value** (cash + unrealized P/L). Risk metrics are computed from both curves.

---

## The Genetic Algorithm (How It Gets Smarter)

### The Big Picture

1. Start with **200 random specimens** (each is a unique set of threshold values)
2. Run each through a backtest → get a `fitness_score`
3. Keep the **top 10%** unchanged (elitism)
4. Breed the rest: pick two good parents → crossover their genes → mutate a bit → make 2 children
5. Repeat for up to **200 generations**

### Fitness Score Formula

```
fitness = 100 × (0.55 × profit + 0.20 × profit_factor + 0.15 × win_rate + 0.10 × P/L per trade)
```

Each component is squished to [-1, +1]:
- **Profit:** `log(profit + 1) / log(3.0)` — log-scaled, rewards profit with diminishing returns
- **Profit factor:** `log(profit_factor) / log(3.0)` — ratio of gross wins to gross losses
- **Win rate:** `(win_rate - 50) / 50` — 50% win rate = neutral, 100% = +1, 0% = -1
- **P/L per trade:** `pl_per_trade / 1000` — average profit or loss per trade

### Diversity Tracking

Each generation also tracks **population diversity** (how different specimens are from each other). If diversity drops too low, the population is converging too fast and might miss better solutions. This is plotted in the 4th subplot of fitness graphs.

### Fallback Behavior

If fewer than 20 specimens beat the average fitness, it relaxes the threshold to `fitness_score > -10` so there are always enough parents to breed from.

---

## Risk Metrics (drawdown.py)

After each backtest, `drawdown.py` computes comprehensive risk analysis from the equity curve:

| Metric | What It Tells You |
|--------|-------------------|
| **Max Drawdown** (USD, %, duration) | Worst peak-to-trough decline and how long it lasted |
| **Calmar Ratio** | Annualized return / max drawdown (risk-adjusted return) |
| **Sortino Ratio** | Excess return / downside deviation (penalizes only bad volatility) |
| **Sharpe Ratio** | Excess return / total volatility (classic risk-adjusted return) |
| **VaR 95% / 99%** | Value at Risk — worst expected loss at 95%/99% confidence |
| **Ulcer Index** | Measure of drawdown depth and duration combined |

Supports both stocks (252 trading days, 6.5 hrs/day) and crypto (365 days, 24 hrs/day) for annualization.

---

## Config — The Knobs You'll Actually Touch

All in `config.py`. Here are the ones you'll care about:

```python
# What to trade
stock_symbol = "XOM"              # Change this for different stocks
crypto_symbol = "ETH/USD"         # Change this for different crypto

# When to look (training data)
start_year, start_month, start_day = 2025, 1, 1
end_year, end_month, end_day = 2025, 8, 7

# Forward test windows (separate dicts: forward_test_sample_3m, forward_test_sample_1m, etc.)

# Money stuff
balance = 2000                    # Starting backtest balance
shares_purchase_qty = 100         # Shares per trade
risk_per_trade_pct = 0.20         # Risk 20% of balance per trade
slippage_pct = 0.003              # 0.3% slippage
take_profit = 0.20                # 20% take profit
stop_loss = 0.10                  # 10% stop loss
stop_loss_mult = 2.0              # ATR-based stop loss multiplier
take_profit_mult = 3.0            # ATR-based take profit multiplier
drawdown_risk = 1.0               # Drawdown risk parameter

# GA settings
max_generations = 200             # Max generations to evolve
max_population = 200              # Specimens per generation
MAX_THREADS = 200                 # Parallel backtest workers
max_active_trades = 10            # Max concurrent open trades
max_elites = 0.10                 # Top 10% kept unchanged (elitism)

# Timeframe
timeframe = TimeFrame.Minute_15   # 15-minute bars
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
├── trade.py                   # Scoring + execution + CSV output + risk integration
├── calculations.py            # Indicator math
├── genetic_testing.py         # GA logic
├── drawdown.py                # Risk metrics (max drawdown, Calmar, Sharpe, etc.)
│
├── populations/
│   ├── genesis.json           # Initial random population
│   ├── generations/           # Active evolution data
│   │   └── 15m-PLUG/          # Currently active: 65+ generations
│   │       ├── generation-0.json
│   │       ├── generation-1.json
│   │       ├── ...
│   │       ├── 15m-PLUG-specimen-trials-generation-0.csv
│   │       ├── top_dog.json   # Best specimen from last gen
│   │       └── gen_0_top_contender.json
│   ├── generations-bak/       # Backed-up generations (17 symbol dirs)
│   ├── generations-pre-drawdown-fix/  # Old runs before drawdown fix
│   └── generations-pre-slippage/    # Old runs before slippage was added
│
├── img/                       # Fitness graph PNGs (22 files)
├── logs/                      # Backtest log files (currently empty)
├── results-pre-drawdown-fix/  # Old-format forward test results
└── trading_signals*.md        # Strategy docs
```

**Generation directory naming:** `{timeframe}-{SYMBOL}` — e.g., `15m-PLUG`, `15m-ETH_USD`, `1m-PLUG`

---

## Paper Trading (Live Mode)

The `paper-trade` command connects to Alpaca's WebSocket for real-time bar data:

- Aggregates trades into **15-minute bars** in real-time
- Checks market hours (9:30 AM – 4:00 PM ET, Mon-Fri) for stocks
- Uses a **hardcoded threshold dict** in `main.py` — not the evolved one
- Submits actual paper orders via Alpaca API with market orders, take-profit, and stop-loss
- Timer runs every 30s (`bar_time_check()`) to close bars on schedule

---

## Known Issues & Gotchas

1. **Duplicate imports** — `main.py` imports `genetic_testing`, `datetime`, `sys` twice. `trade.py` imports `config` twice. Not broken, just messy.

2. **`OptionHistoricalDataClient`** — imported in `main.py` and `trade.py` but never used.

3. **`graph()` function** — has a bug where it overwrites plotted points in a loop and calls `plt.show()` inside the loop. Mostly unused anyway.

4. **CSV columns change** — `flatten_thresholds()` generates column headers dynamically from the threshold dict. If you change the threshold structure, old CSVs will have different columns.

5. **State isolation** — each GA specimen gets a fresh `TradingState()` via `new_config()`. This works because `population_test()` calls it per-specimen before submitting to the thread pool.

6. **Thread safety** — CSV writes in `record_specimen_run()` use `_specimen_lock`. Other shared state (like `state.trade_ledger`) is per-specimen so no contention there.

7. **Genesis path** — was `population/genesis.json` (singular), now fixed to `populations/genesis.json` (plural).

8. **API keys in `.env`** — loaded via `python-dotenv`, not hardcoded in `config.py`.

---

## Workflow Examples

### Evolve a New Symbol

```bash
# 1. Make sure genesis population exists
python -c "import genetic_testing; genetic_testing.population_genesis(200)"

# 2. Run GA evolution (will reuse genesis if it exists)
python main.py genetic-test TSLA

# 3. Wait... this runs up to 200 generations, each with 200 parallel backtests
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
