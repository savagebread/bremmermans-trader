# Alpaca Trading System — Agent Instructions

## Project Overview

This is a **Python backtesting engine** for stocks and crypto that uses technical indicators to generate buy/sell signals, with a **genetic algorithm** layer to optimize indicator thresholds.

**Data source:** Alpaca Markets API (`alpaca-py` library)
**Language:** Python 3.12
**Virtual env:** `.venv/`

**CLI usage:** `python main.py [ACTION] [SYMBOL]` — actions: `forward-test` (default), `genetic-test`, `backtest`, `forward_test`, `paper-trade`. Auto-detects crypto (contains "/") vs stocks.

---

## File Structure

```
alpaca/
├── main.py              # Entry point: GA evolution, forward-test, paper-trade, graphing
├── config.py            # All thresholds, API keys, state class, period map, forward test samples
├── trade.py             # Trade execution, scoring logic, ledger, CSV recording, summary printing
├── calculations.py      # Indicator calculation functions (RSI, MACD, BB, ATR, moving averages, volume)
├── genetic_testing.py   # GA: chromosome generation, mutation, breeding, fitness scoring
├── drawdown.py          # Risk metrics: equity curves, max drawdown, Calmar, Sortino, Sharpe, VaR, Ulcer Index
├── weiner.py            # Quick paper trading check script
├── paper_trade.py       # (removed — paper trading now lives in main.py)
├── trading_signals.md   # Strategy documentation (original)
├── trading_signals_revised.md  # Strategy documentation (updated with fixes)
├── august-2026-drawdown-changes.md  # Dual equity curve implementation plan
├── SESSION_ANALYSIS.md  # Cross-session analysis with convergence study
├── copilot-review.md    # Copilot review notes
├── requirements.txt     # Python dependencies
├── run_symbols.sh       # Shell script for running multiple symbols
├── run_tickers_parallel.sh  # Shell script for parallel ticker execution
├── populations/
│   ├── genesis.json     # Initial GA population (200 specimens, configurable via max_population)
│   ├── generations/     # Active evolution output
│   │   └── 15m-PLUG/    # Currently active: 65+ generations evolved
│   │       ├── generation-{N}.json      # Population JSON for generation N
│   │       ├── 15m-PLUG-specimen-trials-generation-{N}.csv  # Trial results
│   │       ├── top_dog.json             # Best specimen from last generation
│   │       └── gen_0_top_contender.json # Best specimen from generation 0
│   ├── generations-bak/ # Backed-up generations (17 symbol dirs: CRWD, IBM, KO, etc.)
│   ├── generations-pre-drawdown-fix/  # Pre-drawdown data (15m-XRP_USD, 201 gens)
│   └── generations-pre-slippage/  # Pre-slippage generation data (15m-PLUG)
├── img/                 # Fitness graph PNGs (22 files: 15m-ETH_USD, 15m-HTZ, 15m-MGN, 15m-PLUG, 1m-PLUG, etc.)
├── logs/                # Per-backtest log files (currently empty)
├── results-pre-drawdown-fix/  # Old-format forward test results (10 .txt + 10 .md)
├── plugtests/           # Empty directory
├── plug_champion.json   # Pre-defined champion specimen data for PLUG
├── calmar               # Unknown purpose (no extension, ~5KB)
├── main.log             # Main logger output
└── .gitignore
```

---

## Architecture

### Core Flow

1. **`main.py`** loads market data from Alpaca (stock or crypto bars)
2. **`trade.py`** → `compute_signals()` calls `calculations.py` to compute technical indicators: RSI, MACD, Bollinger Bands, ATR, EMAs, volume
3. **`trade.py`** → `compute_signals()` evaluates indicators against thresholds → produces a **trade score** → maps to action (STRONG BUY / BUY / HOLD / SELL / STRONG SELL)
4. **`trade.py`** → `execute_trades()` executes the trade: opens/closes positions, tracks P/L in a ledger
5. At end of backtest: **`trade.py`** records results to per-generation CSV files
6. **Genetic algorithm** (in `main.py`'s `population_test()`): fetches market data **once** via `get_stock_bars_once()`/`get_crypto_bars_once()`, loads specimens from `populations/genesis.json` or generation JSON, runs each through backtest in parallel (`ThreadPoolExecutor`), breeds best performers, saves new generations

### Data Pre-fetch Pattern

`population_test()` calls `get_stock_bars_once()` or `get_crypto_bars_once()` to fetch market data **once before spawning parallel workers**, then passes the same `request_params` and `bars` to all backtest workers. This avoids fetching data per specimen.

### Key Modules

#### `config.py`
- **API credentials:** `api_key`, `secret_key` loaded from `.env` via `python-dotenv`
- **Timezones:** `_ETS` (America/New_York), `_UTC`, `_MORNING` (570 = 9:30 AM), `_CLOSING` (960 = 4:00 PM)
- **`trade_for`:** String flag for trade type ("stocks" or "crypto")
- **Symbols:** `stock_symbol` (default: "XOM"), `crypto_symbol` (default: "ETH/USD")
- **Date range:** Training range `2025-01-01` to `2025-08-07`
- **Forward test samples:** Multiple dictionaries for different time windows: `forward_test_sample_4m`, `forward_test_sample_1y`, `forward_test_sample_2y`, `forward_test_sample_6m`, `forward_test_sample_3m` (active), `forward_test_sample_1m`
- **Balance:** Starting backtest balance (2000)
- **MAX_THREADS:** Max parallel workers (200)
- **max_generations:** Maximum GA generations (200)
- **max_population:** Maximum population size (200)
- **max_elites:** Elitism fraction (0.10 = top 10%)
- **shares_purchase_qty:** Number of shares per trade (100)
- **max_active_trades:** Maximum concurrent open trades (10)
- **risk_per_trade_pct:** Risk percentage of balance per trade (0.20 = 20%)
- **slippage_pct:** Slippage percentage for trade execution (0.003 = 0.3%)
- **take_profit:** Take profit percentage (0.20 = 20%)
- **stop_loss:** Stop loss percentage (0.10 = 10%)
- **stop_loss_mult:** Stop loss multiplier (2.0)
- **take_profit_mult:** Take profit multiplier (3.0)
- **drawdown_risk:** Drawdown risk parameter (1.0)
- **risk_free_rate:** Risk-free rate for Calmar/Sharpe calculations (0.0)
- **timeframe:** Bar timeframe (`TimeFrame.Minute_15` for 15-minute bars)
- **period:** Timeframe display string ("15 Minute")
- **timeframe_file_name:** Filename-safe timeframe string ("15m")
- **period_map:** Indicator period configs keyed by timeframe string (1D, 1H, 30M, 15M, 1M)
- **indicator_thresholds** dict: All 30 threshold values for the scoring system
- **champion:** Pre-defined champion specimen dict (ID: 1262374136972191978, 30 threshold values)
- **new_config():** Factory that creates a fresh `TradingState()` and calls `state.reset()` — used for per-specimen state isolation in `population_test()`
- **TradingState class:** Mutable state shared across modules (ledger, balance, profit, buys/sells, txid, trade_ledger, capital_in_active property, equity curves)
- **TradingState.sync_to_module(module):** Pushes all state attributes into a module's namespace
- **TradingState.sync_from_module(module):** Pulls all state attributes from a module's namespace back into the state object

#### `main.py`
- **parse_args():** CLI argument parser — `python main.py [ACTION] [SYMBOL]`, default action is "forward-test". Auto-detects crypto vs stocks by "/" in symbol. Supports actions: `forward-test`, `genetic-test`, `backtest`, `forward_test`, `paper-trade`
- **get_backtest_logger(symbol):** Creates per-backtest FileHandler logger, writes to `logs/` directory with filename based on symbol, timestamp, and date range
- **get_stock_bars_once(symbol, start_date, end_date)** / **get_crypto_bars_once(symbol, start_date, end_date):** Returns `(request_params, bars)` tuple — used by `population_test()` to pre-fetch data before parallel backtests
- **population_test(symbol, generation, max_population, request_params, bars):** Full GA runner — loads generation JSON, runs parallel backtests via `ThreadPoolExecutor`, sorts CSV by fitness, calls `record_fitness_score_average()` and `fitness_evaluation()`. Returns 4-tuple `(fitness_average, top_performers, average_profit, diversity)`. Skips re-running if CSV already exists.
- **stock_graph()** / **crypto_graph():** Matplotlib visualization of price + indicators (largely unused)
- **get_safe_symbol(symbol):** Utility to sanitize symbols for filenames (replaces "/" with "_")
- **test_top_dog(symbol, trade_type)** / **get_top_dog()** / **get_top_dog_dna():** Tests the top-performing specimen from the last generation, extracts best chromosome
- **get_generation_length(symbol):** Counts existing generations for a symbol
- **is_market_open():** Returns True if current ET time is within regular trading hours (9:30 AM – 4:00 PM ET, Mon-Fri)
- **stock_data_handler(data):** Async WebSocket handler for real-time paper trading with 15-minute bar aggregation logic
- **bar_time_check():** Async timer checking every 30s to close bars
- **main():** Entry point — checks for `populations/genesis.json` (plural), runs up to 200 generations of GA, collects trial data into a list, passes it to `graph_fitness_performance_by_generation()`. Three action branches: `genetic-test`, `forward-test`, `paper-trade`
- **Global state:** `barset` (accumulated bar data for paper trading), `thresholds` (hardcoded threshold dict for paper-trade mode), `last_bar_timestamp`, `bar_lock`, `open_price`, `high`, `low`, `close`, `volume`, `trade_count`, `vwap`

#### `trade.py`
- **get_active_trades(ledger):** Scans `trade_ledger` dict for entries with `"status": "active trade"`. Returns dict of active trades + count.
- **get_active_orders(client, symbol):** Returns the number of open positions via Alpaca TradingClient
- **backtest_trade(symbol, current_price, action, sell_trigger, timestamp, trade_id, state, atr_val):** Executes a single trade (buy/sell) given a symbol, price, action, timestamp, trade_id, and state. Uses `state.trade_ledger` as a **dict keyed by UUID** instead of a list. Supports multiple concurrent trades via `get_active_trades()` and `config.max_active_trades`. Returns 6-tuple `(trade_ledger, balance, profit, buys_ran, sells_ran, trade_id)`.
- **paper_trade(symbol, trade_action, price, atr_val):** Executes live paper trades via Alpaca API with market orders, take-profit, and stop-loss
- **compute_signals(request_params, bars, symbol, thresholds, evaluation_type):** Major function that computes all indicators (via `calculations` module) and produces a fully vectorized DataFrame with trend, RSI, volatility, volume, and trade scores. Volume scoring uses "non volume magnitude" for backtest (non-1m) and "volume magnitude" for paper-trade/forward-test/1m. Dual equity curve records both cash and portfolio values. Returns signal DataFrame.
- **execute_trades(df, symbol, state, evaluation_type):** Iterates through the signal DataFrame and executes trades based on actions. Supports `backtest` and `paper_trade` evaluation types. Includes SL/TP (stop-loss/take-profit) checks for active trades.
- **trade_evaluation(request_params, bars, symbol, thresholds, genetic_test_file, state, evaluation_type, trade_for):** Unified evaluation function that dispatches to `compute_signals()` + `execute_trades()`. Handles both backtest and paper_trade modes. Computes dual equity curve drawdown metrics via `drawdown.py`.
- **stock_evaluation()** / **crypto_evaluation():** Convenience wrappers for stock/crypto evaluation
- **get_trade_data(trade_ledger, balance, profit, buys_ran, sells_ran):** Computes win/loss stats from the ledger
- **sort_csv_by_fitness(file):** Reads CSV, sorts rows by `fitness_score` column descending, overwrites file
- **record_specimen_run()** / **record_trial_run():** Writes results to generation-specific CSV / cumulative `trials.csv`. Uses `_specimen_lock` thread lock for thread safety. Uses `flatten_thresholds()` to serialize nested threshold dicts.
- **print_trade_summary():** Pretty-prints colored backtest results to console with risk metrics, wins, losses, active trades, full ledger
- **flatten_thresholds(d, prefix=""):** Recursively flattens nested dicts into flat `(key, value)` tuples for CSV columns
- **c(text, color, bg=None):** ANSI color wrapper supporting 16 foreground colors + 8 background colors with bold

#### `calculations.py`
- **calculateVolume(frame, window=20):** Volume ratio (current / 20-period average)
- **calculateMovingAverages(frame, window=5, ema_fast=10, ema_slow=200):** SMA, EMA, CMA, 10/20/50/200 EMAs with previous values
- **calculateRSI(frame, period=14):** Standard RSI calculation
- **calculateMACD(frame, fast=12, slow=26, signal=9):** MACD line, signal line, histogram
- **calculateBollingerBands(frame, period=20, num_std=2):** Upper/middle/lower bands, distance, bandwidth (max/min/avg), SMA position
- **calculateATR(frame, period=14):** ATR as percentage of price: `(atr / frame.close) * 100`

#### `genetic_testing.py`
- **clamp(value, minimum, maximum):** Utility to bound a value within a range
- **GA_RANGES dict:** Min/max bounds for each gene (30 threshold parameters) in the GA
- **generate_chromosome():** Creates a random specimen (dict of threshold values)
- **mutate(child):** Randomly mutates genes in a chromosome (~8.33% mutation chance per gene, rolls 1-12, mutates on 6)
- **breed(parent_a, parent_b):** Single-point crossover + mutation to produce two children. Accepts lists of dicts, merges them, generates new random IDs for children.
- **compute_fitness(win_count, loss_count, total_win_amount, total_loss_amount, total_trades, profit, win_rate):** Scores a specimen using 4 bounded, weighted components: **55% log-scaled profit**, **20% profit factor**, **15% win rate**, **10% P/L per trade**. All components normalized to -1 to +1 range.
- **tournament_select(population, k=3):** K-way tournament selection for parent selection
- **select_parents(population, num_children):** Returns parent pairs using tournament selection, avoiding self-mating
- **fitness_evaluation(trial_file, generation, symbol, max_population):** Implements elitism (top 10% kept unchanged), loads generation JSON, selects top performers above average fitness, breeds children via tournament selection + crossover + mutation, saves new generation JSON. Returns `(fitness_score_avg, top_performers)`. **Fallback:** if fewer than 20 top performers above average fitness, relaxes threshold to `fitness_score > -10`.
- **graph_fitness_performance_by_generation(symbol, trialdata):** Creates a **4-subplot** matplotlib figure: (1) individual fitness scatter with jitter, (2) average fitness line, (3) average profit line, (4) diversity per generation. Output saved to `img/{symbol}.png`.
- **record_fitness_score_average(file, generation):** Computes and returns average fitness score and average profit from a CSV file
- **population_genesis(max_pop):** Generates initial population → saves to `populations/genesis.json`
- **measure_diversity(population):** Computes average pairwise gene distance as a fraction of range, sampling up to 50 specimens for performance

#### `drawdown.py`
- **compute_equity_curve(timestamps, balances):** Computes running peaks, drawdowns (USD/percent), and returns from equity/balance series
- **compute_drawdown_metrics(timestamps, balances, trade_for="stocks"):** Computes comprehensive risk metrics: max drawdown (USD/percent/duration), Calmar ratio, Sortino ratio, Sharpe ratio, Value at Risk (95%/99%), Ulcer Index
- **Helpers:** `_compute_max_drawdown_duration()`, `_compute_annualized_return()`, `_get_bars_per_year()` (252 trading days × 6.5 hrs for stocks, 365 × 24 for crypto), `_compute_sharpe()`, `_compute_sortino()`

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

**Stop-loss / Take-profit:** Trades auto-close when `close <= stop_loss` or `open >= take_profit` (configurable percentages in `config.py`). Uses `stop_loss_mult` and `take_profit_mult` for ATR-adjusted exits.

**Slippage:** Buy price uses `current_price * (1 + slippage_pct)`, sell price uses `current_price * (1 - slippage_pct)`.

**Volume scoring modes:**
- **Non-volume magnitude** (backtest, non-1m): Volume as a gate/filter
- **Volume magnitude** (paper-trade, forward-test, 1m bars): Volume contributes directly to score

**Dual equity curve:** Records both **cash value** (cash only) and **portfolio value** (cash + unrealized P/L). Both curves are used to compute separate drawdown metrics via `drawdown.py`.

**New Bollinger Band thresholds:**
- `bb_touch_upper` (default 85): Scored when price touches upper band
- `bb_approach_upper` (default 70-90 in GA): Scored when price approaches upper band but hasn't touched yet
- `bb_touch_lower` (default 1-15 in GA): Scored when price touches lower band
- `bb_approach_lower` (default 10-30 in GA): Scored when price approaches lower band but hasn't touched yet

---

## Genetic Algorithm

### How It Works

1. **Genesis:** 200 random specimens (threshold combinations) generated via `population_genesis()` (configurable via `max_population`)
2. **Evaluation:** Each specimen runs a full backtest → results recorded to per-generation CSV with a `fitness_score` column
3. **Selection:** Best specimens (by fitness) are selected for breeding
4. **Breeding:** `breed()` performs single-point crossover + mutation to create children
5. **New generation:** Children become the next generation's population, saved to `populations/generations/{timeframe}-{SYMBOL}/`
6. **Iteration:** Repeat — each generation should converge toward better threshold combinations

### Fitness Function (`compute_fitness`)

**Formula (4 weighted, bounded components):**

```
fitness = 100.0 * (0.55 * profit_component + 0.20 * pf_component + 0.15 * win_rate_component + 0.10 * pl_per_trade_component)

Where each component is bounded to [-1, +1]:
  profit_component = clamp(log(profit + 1) / log(3.0), -1.0, 1.0)
  pf_component = clamp(log(profit_factor) / log(3.0), -1.0, 1.0)
  win_rate_component = clamp((win_rate - 50) / 50, -1.0, 1.0)
  pl_per_trade_component = clamp(pl_per_trade / pl_scale, -1.0, 1.0)  [pl_scale = 1000]

  profit_factor = gross_wins / gross_losses (capped at 3.0 if no losses)
```

### GA Parameter Ranges (`GA_RANGES` in genetic_testing.py)

| Gene | Min | Max |
|------|-----|-----|
| id | 999999999999999999 | 9999999999999999999 |
| ret_1d_strong | 0.5 | 5.0 |
| ret_3d_strong | 0.5 | 5.0 |
| ret_3d_mild | 0.3 | 3.0 |
| ret_5d_mild | 0.3 | 3.0 |
| ema_deviation | 0.5 | 10.0 |
| rsi_ob_uptrend | 65 | 80 |
| rsi_bull_uptrend | 45 | 65 |
| rsi_osc_uptrend | 30 | 50 |
| rsi_os_uptrend | 20 | 40 |
| rsi_ob_downtrend | 50 | 70 |
| rsi_bear_downtrend | 35 | 55 |
| rsi_osc_downtrend | 20 | 40 |
| rsi_os_downtrend | 10 | 30 |
| rsi_ob_range | 60 | 80 |
| rsi_bull_range | 45 | 65 |
| rsi_osc_range | 35 | 55 |
| rsi_os_range | 20 | 40 |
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

# Run GA evolution loop (default: stock_symbol "XOM", up to 200 generations)
python main.py

# Run GA with specific symbol
python main.py genetic-test AAPL
python main.py genetic-test "BTC/USD"

# Run forward-test (tests top specimen from last generation)
python main.py forward-test AAPL

# Run paper-trade (live WebSocket-based paper trading)
python main.py paper-trade AAPL

# Run genetic testing functions directly
python -c "import genetic_testing; genetic_testing.population_genesis(200)"
python -c "import genetic_testing; genetic_testing.fitness_evaluation()"
```

### Current Default Config
- **Symbol:** XOM (stock)
- **Timeframe:** 15-minute bars
- **Training date range:** 2025-01-01 to 2025-08-07
- **Forward test sample:** `forward_test_sample_3m` (3-month window)
- **Starting balance:** $2,000
- **Shares per trade:** 100 (`shares_purchase_qty`)
- **Risk per trade:** 20% of balance (`risk_per_trade_pct`)
- **Slippage:** 0.3% (`slippage_pct`)
- **Take profit:** 20% (`take_profit`)
- **Stop loss:** 10% (`stop_loss`)
- **Stop loss mult:** 2.0 (`stop_loss_mult`)
- **Take profit mult:** 3.0 (`take_profit_mult`)
- **Drawdown risk:** 1.0 (`drawdown_risk`)
- **Max concurrent trades:** 10 (`max_active_trades`)
- **Parallel workers:** 200 (`MAX_THREADS`)
- **GA max generations:** 200 (`max_generations`)
- **GA max population:** 200 (`max_population`)
- **Elitism:** Top 10% of population kept unchanged each generation (`max_elites`)
- **Champion:** Pre-defined specimen (ID: 1262374136972191978)

---

## Important Notes & Caveats

1. **Scoring logic in `trade.py`:** The vectorized scoring system lives in `trade.py`'s `compute_signals()` function, which uses the `calculations` module for indicator math.

2. **State management:** `config.TradingState()` is created fresh for each specimen via `new_config()`. It's passed through `trade_evaluation()` and mutated by `trade.py`. The `TradingState` class has `sync_to_module()` and `sync_from_module()` methods for pushing/pulling state between modules.

3. **Thread safety:** `trade.record_specimen_run()` uses a threading lock (`_specimen_lock`) for CSV writes.

4. **Trade ledger is a dict keyed by UUID** instead of a list. `state.txid` is still a list (appended with trade IDs via `state.txid.append(trade_id)`), but the actual trade state lives in `state.trade_ledger`. The `backtest_trade()` function supports multiple concurrent trades via `get_active_trades()` and `config.max_active_trades`.

5. **API keys are in `.env`** — loaded via `python-dotenv` in `config.py`. Not hardcoded anymore.

6. **The `graph()` function** has a bug: it loops through ALL symbols in the SMA series but only plots one set of points per iteration, overwriting previous ones. It also calls `plt.show()` inside the loop. Largely unused.

7. **CSV column headers** are generated dynamically by `flatten_thresholds()` which recursively flattens the threshold dict. Columns can change between generations if the threshold structure changes.

8. **GA evolution pipeline:** `population_test()` implements a full evolution loop: load population → parallel backtest → sort by fitness → elitism (top 10%) → tournament selection → crossover + mutation → save new generation. Skips re-running backtests if the trial CSV already exists.

9. **Symbol-specific generation directories:** Each symbol gets its own subdirectory under `populations/generations/{timeframe}-{SYMBOL}/` (e.g., `15m-PLUG/`) containing generation CSVs and JSON files.

10. **Fitness graphs** are saved to `img/{symbol}.png` as 4-subplot PNGs.

11. **`paper_trade.py` removed:** Paper trading functionality is now entirely in `main.py` via `stock_data_handler()` and `bar_time_check()`.

12. **Dual equity curve:** `drawdown.py` computes risk metrics from both cash-only and portfolio-value equity curves. Integrated into `trade_evaluation()`.

13. **Duplicate imports:** `main.py` has duplicate imports for `genetic_testing`, `datetime`, and `sys`. `config` is also imported twice in `trade.py`.

14. **`OptionHistoricalDataClient`** is imported in `main.py` and `trade.py` but never used.

15. **Trend logic:** The trend classification in `compute_signals()` (trade.py) uses correct directional conditions: `df['ret_1d'] > 0` for STRONG UPTREND vs STRONG DOWNTREND, `df['ret_3d'] > 0` for UPTREND vs DOWNTREND.

16. **Genesis path fixed:** `main.py` correctly uses `'populations/genesis.json'` (plural).

17. **Paper trading:** The `paper-trade` action uses WebSocket real-time bar data with 15-minute bar aggregation. Uses a hardcoded threshold dict in `main.py`. Market hours check (`is_market_open()`) restricts stock trading to 9:30 AM – 4:00 PM ET, Mon-Fri.

18. **Diversity tracking:** `measure_diversity()` computes average pairwise gene distance as a fraction of range, sampled to 50 specimens for performance. Tracked per generation and plotted in subplot 4 of fitness graphs.

19. **Risk metrics:** `drawdown.py` provides comprehensive risk analysis: max drawdown (USD/percent/duration), Calmar ratio, Sortino ratio, Sharpe ratio, VaR (95%/99%), Ulcer Index. Supports both stocks (252 trading days, 6.5 hrs/day) and crypto (365 days, 24 hrs/day).

---

## Strategy Documentation

See `trading_signals.md` (original) and `trading_signals_revised.md` (updated with bug fixes, new strategies, and improved scoring). The revised doc proposes:
- Weighted scoring (directional vs volatility indicators)
- Volume as a gate filter rather than a score
- Signal decay for time-sensitive signals
- ADX for regime detection
- ATR-based stop losses and position sizing
- 5 concrete strategies (A through E)

See `august-2026-drawdown-changes.md` for the dual equity curve implementation plan and detailed risk metrics documentation.
