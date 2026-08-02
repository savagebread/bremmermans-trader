# Alpaca Trading System — Agent Instructions

## Project Overview

This is a **Python backtesting engine** for stocks and crypto that uses technical indicators to generate buy/sell signals, with a **genetic algorithm** layer to optimize indicator thresholds.

**Data source:** Alpaca Markets API (`alpaca-py` library)
**Language:** Python 3.12
**Virtual env:** `.venv/`

**CLI usage:** `python main.py [SYMBOL]` — auto-detects crypto (contains "/") vs stocks

---

## File Structure

```
alpaca/
├── main.py              # Entry point, backtest engine, graphing
├── config.py            # All thresholds, API keys, state class, period map
├── trade.py             # Trade execution logic, ledger, CSV recording, summary printing
├── genetic_testing.py   # GA: chromosome generation, mutation, breeding, fitness scoring
├── trials.csv           # Output: backtest results for all population specimens
├── results.txt          # Legacy output (old row-by-row indicator analysis)
├── trading_signals.md   # Strategy documentation (original)
├── trading_signals_revised.md  # Strategy documentation (updated with fixes)
├── populations/
│   ├── genesis.json     # Initial GA population (200 specimens, configurable via max_population)
│   └── generations/     # Evolution output CSVs and JSON population files
│       ├── backups/     # Backed-up generation CSVs
│       └── {SYMBOL}/    # Symbol-specific generation subdirectories (e.g., MMM/, XOM/)
│           ├── generation-{N}.csv      # Trial results for generation N
│           └── generation-{N}.json     # Population JSON for generation N
├── logs/                # Per-backtest log files (symbol + timestamp + date range based, currently empty)
├── main.log             # Main logger output
├── nohup.out            # Output from nohup background runs (can be empty)
└── .gitignore
```

---

## Architecture

### Core Flow

1. **`main.py`** loads market data from Alpaca (stock or crypto bars)
2. **`main.py`** computes technical indicators: RSI, MACD, Bollinger Bands, ATR, EMAs, volume
3. **`main.py`** evaluates indicators against thresholds → produces a **trade score** → maps to action (STRONG BUY / BUY / HOLD / SELL / STRONG SELL)
4. **`trade.py`** executes the trade: opens/closes positions, tracks P/L in a ledger
5. At end of backtest: **`trade.py`** records results to `trials.csv` (per-generation CSVs) and `trials.csv` (cumulative)
6. **Genetic algorithm** (in `main.py`'s `population_test()`): fetches market data **once** via `get_stock_bars_once()`/`get_crypto_bars_once()`, loads specimens from `populations/genesis.json` or generation JSON, runs each through backtest in parallel (`ThreadPoolExecutor`), breeds best performers, saves new generations

### Data Pre-fetch Pattern

`population_test()` calls `get_stock_bars_once()` or `get_crypto_bars_once()` to fetch market data **once before spawning parallel workers**, then passes the same `request_params` and `bars` to all backtest workers. This avoids fetching data per specimen.

### Key Modules

#### `config.py`
- **API credentials:** `api_key`, `secret_key` (Alpaca)
- **`trade_for`:** String flag for trade type ("stocks" or "crypto")
- **Symbols:** `stock_symbol` (default: "XOM"), `crypto_symbol` (default: "ETH/USD")
- **Date range:** `start_year/month/day`, `end_year/month/day`
- **`balance`:** Starting backtest balance ($1,000,000)
- **`MAX_THREADS`:** Max parallel workers (200)
- **`max_generations`:** Maximum GA generations (50)
- **`max_population`:** Maximum population size (200)
- **`shares_purchase_qty`:** Number of shares per trade (50)
- **`max_active_trades`:** Maximum concurrent open trades (10)
- **TradingState class:** Mutable state shared across modules (ledger, balance, profit, buys/sells, txids, trade_ledger)
- **`TradingState.sync_to_module(module)`:** Pushes all state attributes into a module's namespace
- **`TradingState.sync_from_module(module)`:** Pulls all state attributes from a module's namespace back into the state object
- **`period_map`:** Indicator period configs keyed by timeframe string (1d, 1h, 30m, 15m, 1m)
- **`indicator_thresholds` dict:** All threshold values for the scoring system (RSI levels, BB levels, volume ratios, ATR limits, score boundaries)
- **New thresholds:** `bb_approach_upper` (80), `bb_approach_lower` (20), `buy` (1.5), `sell` (-0.5)

#### `main.py`
- **`parse_args()`:** CLI argument parser — `python main.py [SYMBOL]`, auto-detects crypto vs stocks by "/" in symbol
- **`get_backtest_logger(symbol)`:** Creates per-backtest FileHandler logger, writes to `logs/` directory with filename based on symbol, timestamp, and date range
- **Indicator calculators:** `calculateRSI()`, `calculateMACD()`, `calculateBollingerBands()`, `calculateATR()`, `calculateMovingAverages()`, `calculateVolume()`
- **`backtest()`:** The main backtesting function. Takes bars data + thresholds, computes all indicators, evaluates scoring logic, generates actions, calls `trade.backtest_trade()`. Accepts `genetic_test_file` parameter for specimen CSV output.
- **`get_stock_bars_once(symbol)` / `get_crypto_bars_once(symbol)`:** Returns `(request_params, bars)` tuple — used by `population_test()` to pre-fetch data before parallel backtests
- **`stock_backtest()` / `crypto_backtest()`:** Convenience wrappers that fetch data and call `backtest()`
- **`new_config()`:** Factory that creates a fresh `TradingState()` and calls `state.reset()` — used for per-specimen state isolation in `population_test()`
- **`population_test(symbol, trade_type, generation, max_population)`:** Full GA runner — pre-fetches market data once, loads generation JSON, runs parallel backtests via `ThreadPoolExecutor`, sorts CSV by fitness, calls `record_fitness_score_average()` and `fitness_evaluation()`. Returns 3-tuple `(fitness_average, top_performers, average_profit)`. Skips re-running if CSV already exists.
- **`main()`:** Entry point — checks for `population/genesis.json` (note: uses singular "population" — see Important Notes), runs up to 50 generations of GA, collects trial data into a list, passes it to `graph_fitness_performance_by_generation()`.
- **`graph()`:** Matplotlib visualization of price + indicators (largely unused currently)
- **`stock_graph()` / `crypto_graph()`:** Convenience wrappers around `graph()` for stock/crypto symbols
- **Note:** Lines ~313-361 contain a **commented-out row-by-row backtest** version (the old implementation). The active code (lines ~142-311) uses **vectorized pandas/numpy** for performance.

#### `trade.py`
- **`get_active_trades(ledger)`:** Scans `trade_ledger` dict for entries with `"status": "active trade"`. Returns dict of active trades + count.
- **`backtest_trade()`:** Executes a single trade (buy/sell) given a symbol, price, action, timestamp, trade_id, and trade state. Now uses `state.trade_ledger` as a **dict keyed by UUID** instead of a list. Supports multiple concurrent trades via `get_active_trades()` and `config.max_active_trades`. Returns `trade_id` (UUID string) on successful buy.
- **`get_trade_data()`:** Computes win/loss stats from the ledger
- **`sort_csv_by_fitness(file)`:** Reads CSV, sorts rows by `fitness_score` column descending, overwrites file
- **`record_trial_run()` / `record_specimen_run()`:** Writes results to CSV (trials.csv or generation-specific CSV). `record_specimen_run()` uses `_specimen_lock` thread lock for thread safety.
- **`print_trade_summary()`:** Pretty-prints colored backtest results to console
- **`flatten_thresholds(d, prefix="")`:** Recursively flattens nested dicts into flat `(key, value)` tuples for CSV columns
- **`c(text, color, bg=None)`:** ANSI color wrapper supporting 16 foreground colors + 8 background colors with bold

#### `genetic_testing.py`
- **`clamp(value, minimum, maximum)`:** Utility to bound a value within a range
- **`GA_RANGES` dict:** Min/max bounds for each gene (threshold parameter) in the GA
- **`generate_chromosome()`:** Creates a random specimen (dict of threshold values)
- **`mutate(child)`:** Randomly mutates genes in a chromosome (~8% mutation chance per gene)
- **`breed(parent_a, parent_b)`:** Single-point crossover + mutation to produce two children. Accepts lists of dicts, merges them, generates new random IDs for children.
- **`compute_fitness(win_count, loss_count, total_win_amount, total_loss_amount, total_trades, profit, win_rate)`:** Scores a specimen using bounded, weighted components: 60% tanh-scaled profit, 30% log-scaled profit factor, 10% bounded win rate. All components normalized to -1 to +1 range.
- **`tournament_select(population, k=3)`:** K-way tournament selection for parent selection
- **`select_parents(population, num_children)`:** Returns parent pairs using tournament selection, avoiding self-mating
- **`fitness_evaluation(trial_file, generation, symbol, max_population)`:** Implements elitism (top 10% kept unchanged), loads generation JSON, selects top performers above average fitness, breeds children via tournament selection + crossover + mutation, saves new generation JSON. Returns `(fitness_score_avg, top_performers)`. **Fallback:** if fewer than 20 top performers above average fitness, relaxes threshold to `fitness_score > -10`.
- **`graph_fitness_performance_by_generation(symbol, trialdata)`:** Creates a 3-subplot matplotlib figure: (1) individual fitness scatter with jitter, (2) average fitness line, (3) average profit line
- **`record_fitness_score_average(file, generation)`:** Computes and returns average fitness score and average profit from a CSV file
- **`population_genesis(max_pop)`:** Generates initial population → saves to `populations/genesis.json`

---

## Scoring System

The backtest evaluates **4 score components** that combine into a final **trade score**:

| Component | Weight | Range | Description |
|-----------|--------|-------|-------------|
| **Trend Score** | 1x | -2 to +2 | Based on EMA trend direction (STRONG DOWNTREND=-2, DOWNTREND=-1, RANGING=0, UPTREND=+1, STRONG UPTREND=+2) |
| **RSI Score** | 1x | -4 to +4 | Context-aware: thresholds shift based on trend direction |
| **Volatility Score** | 0.5x | ~-4 to +4 | Combines Bollinger Band position, bandwidth, ATR, MACD crosses |
| **Volume Score** | 1x | -1 to +1 | Based on volume relative to 20-period average |

**Formula:** `trade_score = trend_score + rsi_score + (volatility_score * 0.5) + volume_score`

**Action mapping:**
- `trade_score >= strong_buy` (default 1.5 to 5.0 in GA) → STRONG BUY
- `trade_score >= buy` (default 0.5 to 3.0 in GA) → BUY
- `trade_score <= strong_sell` (default -5.0 to -1.5 in GA) → STRONG SELL
- `trade_score <= sell` (default -2.0 to -0.5 in GA) → SELL
- else → HOLD

**Trade execution:** Only STRONG BUY opens a position. Only STRONG SELL closes a position. BUY/SELL are informational.

**New Bollinger Band thresholds:**
- `bb_approach_upper` (default 80): Scored when price approaches upper band but hasn't touched yet
- `bb_approach_lower` (default 20): Scored when price approaches lower band but hasn't touched yet

---

## Genetic Algorithm

### How It Works

1. **Genesis:** 200 random specimens (threshold combinations) generated via `population_genesis()` (configurable via `max_population`)
2. **Evaluation:** Each specimen runs a full backtest → results recorded to CSV with a `fitness_score` column
3. **Selection:** Best specimens (by fitness) are selected for breeding
4. **Breeding:** `breed()` performs single-point crossover + mutation to create children
5. **New generation:** Children become the next generation's population, saved to `populations/generations/`
6. **Iteration:** Repeat — each generation should converge toward better threshold combinations

### Fitness Function (`compute_fitness`)

**New formula (weighted, bounded components):**

```
fitness = 100.0 * (0.60 * profit_component + 0.30 * pf_component + 0.10 * win_rate_component)

Where each component is bounded to [-1, +1]:
  profit_component = tanh(profit / profit_scale)    [profit_scale = 1000]
  pf_component = clamp(log(profit_factor) / log(3.0), -1.0, 1.0)
  win_rate_component = clamp((win_rate - 50) / 50, -1.0, 1.0)

  profit_factor = gross_wins / gross_losses (capped at 3.0 if no losses)
```

**Old formula (commented out):**
```
fitness = profit_factor + (win_rate_score * 10) + (trade_score * 5) + profit_score
Penalty: if profit < 0, fitness *= 0.5
```

### GA Parameter Ranges (`GA_RANGES` in genetic_testing.py)

| Gene | Min | Max |
|------|-----|-----|
| ret_1d_strong | 0.5 | 5.0 |
| ret_3d_strong | 0.5 | 5.0 |
| ret_3d_mild | 0.3 | 3.0 |
| ret_5d_mild | 0.3 | 3.0 |
| ema_deviation | 0.5 | 10.0 |
| rsi_* (various) | 10-80 | context-dependent |
| bb_touch_upper | 85 | 99 |
| bb_approach_upper | 70 | 90 |
| bb_touch_lower | 1 | 15 |
| bb_approach_lower | 10 | 30 |
| bb_bw_squeeze | -80 | -30 |
| bb_bw_surge | 30 | 80 |
| vol_high | 0.8 | 2.0 |
| vol_neutral | 0.5 | 1.0 |
| atr_high | 1.0 | 5.0 |
| atr_low | 0.2 | 1.5 |
| strong_buy | 1.5 | 5.0 |
| buy | 0.5 | 3.0 |
| strong_sell | -5.0 | -1.5 |
| sell | -2.0 | -0.5 |

---

## Running the System

```bash
# Activate virtual environment
source .venv/bin/activate

# Run GA evolution loop (default: stock_symbol "XOM", up to 50 generations)
python main.py

# Run GA with specific symbol
python main.py AAPL
python main.py "BTC/USD"

# Run genetic testing functions directly
python -c "import genetic_testing; genetic_testing.population_genesis(200)"
python -c "import genetic_testing; genetic_testing.fitness_evaluation()"
```

### Current Default Config
- **Symbol:** XOM (stock)
- **Timeframe:** 15-minute bars
- **Date range:** 2026-01-01 to 2026-06-07
- **Starting balance:** $1,000,000
- **Shares per trade:** 50 (`shares_purchase_qty`)
- **Max concurrent trades:** 10 (`max_active_trades`)
- **Parallel workers:** 200 (`MAX_THREADS`)
- **GA max generations:** 50 (`max_generations`)
- **GA max population:** 200 (`max_population`)
- **Elitism:** Top 10% of population kept unchanged each generation

---

## Important Notes & Caveats

1. **Two backtest implementations:** The vectorized version (active, lines ~142-311) and the row-by-row version (commented out, lines ~313-361). They produce different results — the commented-out version has slightly different trend logic and uses `state.txid` differently.

2. **State management:** `config.TradingState()` is created fresh for each specimen via `new_config()`. It's passed through `backtest()` and mutated by `trade.py`. The `TradingState` class now has `sync_to_module()` and `sync_from_module()` methods for pushing/pulling state between modules.

3. **Thread safety:** `trade.record_specimen_run()` uses a threading lock (`_specimen_lock`) for CSV writes.

4. **Trade ledger is now a dict keyed by UUID** instead of a list. `state.txid` is still a list (appended with trade IDs via `state.txid.append(trade_id)`), but the actual trade state lives in `state.trade_ledger`. The `backtest_trade()` function supports multiple concurrent trades via `get_active_trades()` and `config.max_active_trades`, though the backtest loop still only holds one position at a time via `in_position` flag.

5. **API keys are hardcoded** in `config.py` — not ideal for production but fine for personal use.

6. **The `graph()` function** has a bug: it loops through ALL symbols in the SMA series but only plots one set of points per iteration, overwriting previous ones. It also calls `plt.show()` inside the loop.

7. **CSV column headers** are generated dynamically by `flatten_thresholds()` which recursively flattens the threshold dict. This means columns can change between generations if the threshold structure changes.

8. **GA evolution pipeline:** `population_test()` implements a full evolution loop: load population → parallel backtest → sort by fitness → elitism (top 10%) → tournament selection → crossover + mutation → save new generation. Skips re-running backtests if the trial CSV already exists.

9. **Symbol-specific generation directories:** Each symbol gets its own subdirectory under `populations/generations/{SYMBOL}/` containing generation CSVs and JSON files.

10. **Results files:** `trials.csv` has grown to 84,549 rows (41 columns) with extensive GA trial data. Generation data exists for symbol "MMM" (8 generations of trials in `populations/generations/MMM/`).

11. **Duplicate imports:** `main.py` has duplicate imports for `genetic_testing`, `datetime`, and `sys` (lines 13/19, 4/21, 16/22).

12. **`OptionHistoricalDataClient`** is imported in `main.py` (line 3) but never used.

13. **Trend logic bug fix:** The trend classification in `backtest()` (lines 184-211) uses correct directional conditions: `df['ret_1d'] > 0` for STRONG UPTREND vs STRONG DOWNTREND, `df['ret_3d'] > 0` for UPTREND vs DOWNTREND. The original `trading_signals.md` had a bug where `|ret_3d| >= 2.5%` would trigger both UPTREND and DOWNTREND for negative returns.

14. **`population/genesis.json` typo:** `main.py` line 688 checks `os.path.exists('population/genesis.json')` using singular "population" but the actual directory is `populations/` (plural). This means the genesis check always fails and `population_genesis()` is called every run.

---

## Strategy Documentation

See `trading_signals.md` (original) and `trading_signals_revised.md` (updated with bug fixes, new strategies, and improved scoring). The revised doc proposes:
- Weighted scoring (directional vs volatility indicators)
- Volume as a gate filter rather than a score
- Signal decay for time-sensitive signals
- ADX for regime detection
- ATR-based stop losses and position sizing
- 5 concrete strategies (A through E)
