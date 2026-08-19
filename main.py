from alpaca.data.timeframe import TimeFrame
from alpaca.data import CryptoHistoricalDataClient, StockBarsRequest, StockHistoricalDataClient, OptionHistoricalDataClient, CryptoBarsRequest
from alpaca.data.live import CryptoDataStream, StockDataStream
from datetime import datetime, timedelta, timezone
from alpaca.trading.client import TradingClient
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import trade
import asyncio
import config
import threading
import crypto_query
import logging
import genetic_testing
import os
from zoneinfo import ZoneInfo
import json
import calculations
from concurrent.futures import ThreadPoolExecutor
import sys
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

# Main logger → main.log
main_logger = logging.getLogger("main-logger")
main_logger.setLevel(logging.DEBUG)
main_fh = logging.FileHandler("main.log", encoding="utf-8")
main_fh.setLevel(logging.DEBUG)
main_fh.setFormatter(logging.Formatter(LOG_FORMAT))
main_logger.addHandler(main_fh)

# Single trading state instance shared across modules
#state = config.TradingState()
thresholds = {}


last_bar_timestamp = datetime.now(config._UTC)


def is_market_open():
    """Return True if current ET time is within regular trading hours on a weekday."""
    now_et = datetime.now(config._ETS)
    if now_et.weekday() >= 5:          # Sat=5, Sun=6
        return False
    minutes = now_et.hour * 60 + now_et.minute
    open = config._MORNING <= minutes < config._CLOSING
    print(f'Market open is {open}')
    return open

def parse_args():
    """Parse CLI arguments: python main.py [SYMBOL]"""
    symbol = sys.argv[2] if len(sys.argv) > 2 else config.stock_symbol
    execution_mode = sys.argv[1] if len(sys.argv) > 1 else "forward-test" #genetic_backtest #backtest #forward_test
    # Auto-detect: crypto symbols use "/" format (e.g., ETH/USD)
    if "/" in symbol:
        trade_for = "crypto"
    else:
        trade_for = "stocks"
    return symbol, trade_for, execution_mode

# Backtest logger → backtest.log (date range + symbol based)
def get_backtest_logger(symbol):
    """Create a backtest logger with a filename based on the date range and symbol."""
    logger = logging.getLogger("backtest-logger")
    logger.setLevel(logging.DEBUG)
    # Remove any existing handlers to avoid duplicates on repeated calls
    logger.handlers.clear()
    now = f'{datetime.now(config._UTC).hour}:{datetime.now(config._UTC).minute}'
    safe_symbol = symbol.replace("/", "_")
    filename = f"logs/{safe_symbol}-{now}-{config.start_year}-{config.start_month}-{config.start_day}-{config.end_year}-{config.end_month}-{config.end_day}-backtest.log"
    fh = logging.FileHandler(filename, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(fh)
    return logger
crypto_client = CryptoHistoricalDataClient()
stock_client = StockHistoricalDataClient(config.api_key, config.secret_key)
option_client = OptionHistoricalDataClient(config.api_key, config.secret_key)

def graph(request_params, bars, symbol):

    # access bars as list - important to note that you must access by symbol key
    # even for a single symbol request - models are agnostic to number of symbols
    open_xpoint = np.array([])
    open_ypoint = np.array([])
    sma_xpoint = np.array([])
    sma_ypoint = np.array([])
    ema_xpoint = np.array([])
    ema_ypoint = np.array([])
    cma_xpoint = np.array([])
    cma_ypoint = np.array([])
    rsi_xpoint = np.array([])
    rsi_ypoint = np.array([])
    macd_xpoint = np.array([])
    macd_ypoint = np.array([])
    macd_signal_xpoint = np.array([])
    macd_signal_ypoint = np.array([])
    bb_upper_xpoint = np.array([])
    bb_upper_ypoint = np.array([])
    bb_lower_xpoint = np.array([])
    bb_lower_ypoint = np.array([])
    atr_xpoint = np.array([])
    atr_ypoint = np.array([])
    ten_ema_xpoint = np.array([])
    ten_ema_ypoint = np.array([])
    twenty_ema_xpoint = np.array([])
    twenty_ema_ypoint = np.array([])
    fifty_ema_xpoint = np.array([])
    fifty_ema_ypoint = np.array([])
    two_hundred_ema_xpoint = np.array([])
    two_hundred_ema_ypoint = np.array([])

    # Derive indicator periods from the request timeframe
    tf_str = str(request_params.timeframe)  # e.g., '1 Day'

    periods = config.period_map.get(tf_str, config.period_map[config.period])

    rsi = calculations.calculateRSI(bars.df, period=periods["rsi"])
    macd, macd_signal, macd_hist = calculations.calculateMACD(bars.df, periods["macd_fast"], periods["macd_slow"], periods["macd_signal"])
    bb_upper, bb_mid, bb_lower, bb_distance, bb_median_distance_from_upper, bb_median_distance_from_lower, bb_bandwidth, bb_bandwidth_max, bb_bandwidth_min, bb_bandwidth_avg, bb_sma_position = calculations.calculateBollingerBands(bars.df, period=periods["bb"])
    atr = calculations.calculateATR(bars.df, period=periods["atr"])
    sma, ema, cma, ten_ema, ten_prev_ema, twenty_ema, prev_twenty_ema, fifty_ema, prev_fifty_ema, two_hundred_ema = calculations.calculateMovingAverages(bars.df, window=periods["sma"])
    #print(sma)
    for (symbol,ts), value in sma.items():
        if pd.notna(value):
            #print(f"{ts} | {value}")
            sma_xpoint = np.append(sma_xpoint, ts)
            sma_ypoint = np.append(sma_ypoint, value)
        #print(sma.index.get_level_values('timestamp'))

    for (symbol,ts), value in ema.items():
        if pd.notna(value):
            #print(f"{ts} | {value}")
            ema_xpoint = np.append(ema_xpoint, ts)
            ema_ypoint = np.append(ema_ypoint, value)
        #print(sma.index.get_level_values('timestamp'))

    for (symbol,ts), value in cma.items():
        if pd.notna(value):
            #print(f"{ts} | {value}")
            cma_xpoint = np.append(cma_xpoint, ts)
            cma_ypoint = np.append(cma_ypoint, value)
        #print(sma.index.get_level_values('timestamp'))

    for series, label in [(sma, 'sma'), (ema, 'ema'), (cma, 'cma'),
                          (rsi, 'rsi'), (macd, 'macd'), (macd_signal, 'macd_signal'),
                          (bb_upper, 'bb_upper'), (bb_lower, 'bb_lower'), (atr, 'atr'),
                          (ten_ema, 'ten_ema'), (twenty_ema, 'twenty_ema'),
                          (fifty_ema, 'fifty_ema'), (two_hundred_ema, 'two_hundred_ema')]:
        if isinstance(series, pd.DataFrame):
            series = series.iloc[:, 0]  # take first column if DataFrame
        for (symbol, ts), value in series.items():
            if pd.notna(value):
                if label == 'sma':
                    sma_xpoint = np.append(sma_xpoint, ts)
                    sma_ypoint = np.append(sma_ypoint, value)
                elif label == 'ema':
                    ema_xpoint = np.append(ema_xpoint, ts)
                    ema_ypoint = np.append(ema_ypoint, value)
                elif label == 'cma':
                    cma_xpoint = np.append(cma_xpoint, ts)
                    cma_ypoint = np.append(cma_ypoint, value)
                elif label == 'rsi':
                    rsi_xpoint = np.append(rsi_xpoint, ts)
                    rsi_ypoint = np.append(rsi_ypoint, value)
                elif label == 'macd':
                    macd_xpoint = np.append(macd_xpoint, ts)
                    macd_ypoint = np.append(macd_ypoint, value)
                elif label == 'macd_signal':
                    macd_signal_xpoint = np.append(macd_signal_xpoint, ts)
                    macd_signal_ypoint = np.append(macd_signal_ypoint, value)
                elif label == 'bb_upper':
                    bb_upper_xpoint = np.append(bb_upper_xpoint, ts)
                    bb_upper_ypoint = np.append(bb_upper_ypoint, value)
                elif label == 'bb_lower':
                    bb_lower_xpoint = np.append(bb_lower_xpoint, ts)
                    bb_lower_ypoint = np.append(bb_lower_ypoint, value)
                elif label == 'atr':
                    atr_xpoint = np.append(atr_xpoint, ts)
                    atr_ypoint = np.append(atr_ypoint, value)
                elif label == 'ten_ema':
                    ten_ema_xpoint = np.append(ten_ema_xpoint, ts)
                    ten_ema_ypoint = np.append(ten_ema_ypoint, value)
                elif label == 'twenty_ema':
                    twenty_ema_xpoint = np.append(twenty_ema_xpoint, ts)
                    twenty_ema_ypoint = np.append(twenty_ema_ypoint, value)
                elif label == 'fifty_ema':
                    fifty_ema_xpoint = np.append(fifty_ema_xpoint, ts)
                    fifty_ema_ypoint = np.append(fifty_ema_ypoint, value)
                elif label == 'two_hundred_ema':
                    two_hundred_ema_xpoint = np.append(two_hundred_ema_xpoint, ts)
                    two_hundred_ema_ypoint = np.append(two_hundred_ema_ypoint, value)

    for bars in bars[symbol]:
        #print(bars.close, bars.timestamp)
        open_xpoint = np.append(open_xpoint, bars.timestamp)
        open_ypoint = np.append(open_ypoint, bars.open)

        # --- Main Price Chart ---
        plt.figure(figsize=(14, 8))

        plt.subplot(4, 1, 1)  # Price + BB
        plt.plot(open_xpoint, open_ypoint, label='Open', alpha=0.7)
        #plt.plot(sma_xpoint, sma_ypoint, label=f'SMA ({periods["sma"]})')
        #plt.plot(ema_xpoint, ema_ypoint, label=f'EMA ({periods["sma"]})')
        plt.plot(bb_upper_xpoint, bb_upper_ypoint, label='BB Upper', linestyle='--', alpha=0.7)
        plt.plot(bb_lower_xpoint, bb_lower_ypoint, label='BB Lower', linestyle='--', alpha=0.7)
        plt.plot(ten_ema_xpoint, ten_ema_ypoint, label='EMA (10)', linestyle=':', alpha=0.8)
        plt.plot(twenty_ema_xpoint, twenty_ema_ypoint, label='EMA (20)', linestyle=':', alpha=0.8)
        plt.plot(fifty_ema_xpoint, fifty_ema_ypoint, label='EMA (50)', linestyle=':', alpha=0.8)
        plt.plot(two_hundred_ema_xpoint, two_hundred_ema_ypoint, label='EMA (200)', linestyle=':', alpha=0.8)
        plt.title('Price + Moving Averages + Bollinger Bands')
        plt.legend()
        plt.grid(True)

        # --- RSI ---
        plt.subplot(4, 1, 2)  # RSI
        plt.plot(rsi_xpoint, rsi_ypoint, label='RSI', color='purple')
        plt.axhline(70, color='red', linestyle='--', alpha=0.5, label='Overbought (70)')
        plt.axhline(30, color='green', linestyle='--', alpha=0.5, label='Oversold (30)')
        plt.title('RSI')
        plt.legend()
        plt.grid(True)
        plt.ylim(0, 100)

        # --- MACD ---
        plt.subplot(4, 1, 3)  # MACD
        plt.plot(macd_xpoint, macd_ypoint, label='MACD', color='blue')
        plt.plot(macd_signal_xpoint, macd_signal_ypoint, label='Signal', color='orange')
        plt.title('MACD')
        plt.legend()
        plt.grid(True)

        # --- ATR ---
        #plt.subplot(4, 1, 4)  # ATR
        #plt.plot(atr_xpoint, atr_ypoint, label='ATR', color='brown')
        #plt.title('ATR')
        #plt.legend()
        #plt.grid(True)

        #plt.tight_layout()
        plt.show()

def stock_graph():
    request_params = StockBarsRequest(
                            symbol_or_symbols=[config.stock_symbol],
                            timeframe=config.timeframe,
                            start=datetime(config.start_year, config.start_month, config.start_day),
                            end=datetime(config.end_year, config.end_month, config.end_day)
                     )

    #bars = client.get_crypto_bars(request_params)
    bars = stock_client.get_stock_bars(request_params)
    # convert to dataframe
    graph(request_params, bars, config.stock_symbol)

def crypto_graph():
    request_params = CryptoBarsRequest(
                            symbol_or_symbols=[config.crypto_symbol],
                            timeframe=config.timeframe,
                            start=datetime(config.start_year, config.start_month, config.start_day),
                            end=datetime(config.end_year, config.end_month, config.end_day)
                     )

    #bars = client.get_crypto_bars(request_params)
    bars = crypto_client.get_crypto_bars(request_params)
    # convert to dataframe
    graph(request_params, bars, config.crypto_symbol)

def get_stock_bars_once(symbol, start_date, end_date):
    request_params = StockBarsRequest(
                            symbol_or_symbols=[symbol],
                            timeframe=config.timeframe,
                            start=datetime(start_date[0], start_date[1], start_date[2]),
                            end=datetime(end_date[0], end_date[1], end_date[2])
                     )


    bars = stock_client.get_stock_bars(request_params)
    return request_params, bars

def get_crypto_bars_once(symbol, start_date, end_date):
    request_params = CryptoBarsRequest(
                            symbol_or_symbols=[symbol],
                            timeframe=config.timeframe,
                            start=datetime(start_date[0], start_date[1], start_date[2]),
                            end=datetime(end_date[0], end_date[1], end_date[2])
                     )


    bars = crypto_client.get_crypto_bars(request_params)
    return request_params, bars

def population_test(symbol, generation, max_population, request_params, bars, trade_for):

    #print('got the data')
    safe_symbol = symbol.replace("/", "_")

    generation_dir = f'populations/generations/{config.timeframe_file_name}-{safe_symbol}'
    if not os.path.isdir(generation_dir):
        os.makedirs(generation_dir)

    trial_results_file = f'{generation_dir}/{config.timeframe_file_name}-{safe_symbol}-specimen-trials-generation-{generation}.csv'
    generation_file = f'{generation_dir}/generation-{generation}.json'

    if generation == 0:
        generation_file = 'populations/genesis.json'
    #print(f"Using Generation File: {generation_file} and Trial File: {trial_results_file}\n")
    with open(generation_file) as population_data:
        population = json.load(population_data)
        #print(population[0])
        diversity = genetic_testing.measure_diversity(population)
        #print(f"Diversity: {diversity}")
        # records specimen run based on genetic backtesting
        # if file doesn't exist lets go ahead and calculate, if not use existing data
        if not os.path.isfile(trial_results_file):
            with ThreadPoolExecutor(max_workers=config.MAX_THREADS) as executor:
                #print("Shiii")
                futures = []
                for specimen in population:
                    #print(specimen)
                    state_config = config.new_config()
                    futures.append(executor.submit(trade.trade_evaluation, request_params, bars, symbol, specimen, trial_results_file, state_config,"backtest", trade_for))
                #print("iiiihS")
                # Wait for all to complete
                for future in futures:
                    future.result()

    if os.path.isfile(trial_results_file):
        #print("Running csv fitness sorting")
        trade.sort_csv_by_fitness(trial_results_file)
        #print("Recording Fitness Score Averages")
        df = pd.read_csv(trial_results_file)
        average_profit = df["profit"].mean()
        fitness_average = df["fitness_score"].mean()

        fitness_average, top_performers = genetic_testing.fitness_evaluation(trial_results_file, generation, safe_symbol, max_population)
        #print(f"Fitness evaluation complete: {fitness_average} {top_performers}")
        return fitness_average, top_performers, average_profit, diversity

    else:
        print(f"No trades recorded for {symbol} — skipping sort.")

def get_safe_symbol(symbol):
    return symbol.replace("/", "_")

def get_top_dog_dna(symbol):
    with open(f'populations/generations/{config.timeframe_file_name}-{symbol}/top_dog.json') as top_dog:
        #print(top_dog)
        #print(config.forward_test_sample_4m)
        top_dog = json.load(top_dog)
        print(top_dog)
        return top_dog

def test_top_dog(symbol,trade_type,evaluation_type):
    #print(trade_type)
    safe_symbol = get_safe_symbol(symbol)
    #print(config.timeframe_file_name,safe_symbol)
    with open(f'populations/generations/{config.timeframe_file_name}-{safe_symbol}/top_dog.json') as top_dog:
        #print(top_dog)
        #print(config.forward_test_sample_4m)
        top_dog = json.load(top_dog)
        print(top_dog)
        for key, test_range in config.test_sample.items():
            #print(key,test_range)
            print(f"Testing {key} {test_range[0][2]}-{test_range[0][1]}-{test_range[0][0]} to {test_range[1][2]}-{test_range[1][1]}-{test_range[1][0]}")
            #print(test_range[0][0], test_range[0][1], test_range[0][2])
            #print(test_range[1][0], test_range[1][1], test_range[1][2])
            try:
                if trade_type == "stocks":
                    trade.stock_evaluation(top_dog,"",symbol,evaluation_type, None,config.timeframe, test_range, key)
                elif trade_type == "crypto":
                    trade.crypto_evaluation(top_dog,"",symbol,evaluation_type, None,config.timeframe, test_range, key)
                print(f"{key} complete.")
            except Exception as e:
                print(f"Unable to test {key}: {e}")



def get_top_dog(symbol):
    safe_symbol = get_safe_symbol(symbol)
    # Extract top contender chromosome from last generation's trial CSV
    last_gen = config.max_generations - 1
    first_trial_file = f'populations/generations/{config.timeframe_file_name}-{safe_symbol}/{config.timeframe_file_name}-{safe_symbol}-specimen-trials-generation-0.csv'
    last_trial_file = f'populations/generations/{config.timeframe_file_name}-{safe_symbol}/{config.timeframe_file_name}-{safe_symbol}-specimen-trials-generation-{last_gen}.csv'

    # get first top contenders results
    if os.path.isfile(first_trial_file):
        trial_df = pd.read_csv(first_trial_file).sort_values("fitness_score", ascending=False)
        if len(trial_df) > 0:
            top_row = trial_df.iloc[0]
            top_chromosome = {}
            for gene, (low, high) in genetic_testing.GA_RANGES.items():
                val = top_row.get(gene)
                if val is not None:
                    if isinstance(low, int):
                        top_chromosome[gene] = int(val)
                    else:
                        top_chromosome[gene] = round(float(val), 2)
            with open(f"populations/generations/{config.timeframe_file_name}-{safe_symbol}/gen_0_top_contender.json", "w") as f:
                json.dump(top_chromosome, f, indent=4)
            print(f"Top contender saved (fitness: {trial_df.iloc[0]['fitness_score']:.2f})")


    # get top results
    if os.path.isfile(last_trial_file):
        trial_df = pd.read_csv(last_trial_file).sort_values("fitness_score", ascending=False)
        if len(trial_df) > 0:
            top_row = trial_df.iloc[0]
            top_chromosome = {}
            for gene, (low, high) in genetic_testing.GA_RANGES.items():
                val = top_row.get(gene)
                if val is not None:
                    if isinstance(low, int):
                        top_chromosome[gene] = int(val)
                    else:
                        top_chromosome[gene] = round(float(val), 2)
            with open(f"populations/generations/{config.timeframe_file_name}-{safe_symbol}/top_dog.json", "w") as f:
                json.dump(top_chromosome, f, indent=4)
            print(f"Top contender saved (fitness: {trial_df.iloc[0]['fitness_score']:.2f})")

def get_generation_length(symbol):
    gen = 0
    trial_file = f'populations/generations/{config.timeframe_file_name}-{symbol}/{config.timeframe_file_name}-{symbol}-specimen-trials-generation'
    for generation in range(config.max_generations):
        if os.path.isfile(f'{trial_file}-{generation}.csv'):
            gen += 1
    return gen





new_interval = False
bar_lock = asyncio.Lock() # lock candlesticks / bars per interval
last_bar_timestamp = None
last_bar_wall_clock = datetime.now(config._UTC) # computer time
last_bar_interval = -1  # tracks which 15-min interval (0,1,2,3) the last bar belongs to
open_price,high,close,volume,trade_count,vwap = 0.0,0.0,0.0,0.0,0.0,0.0
#volume = 0
#trade_count = 0
low = float('inf')
async def stock_data_handler(data):
    global last_bar_timestamp, last_bar_wall_clock, last_bar_interval, high,low,close,volume,trade_count,vwap, barset, open_price, new_interval
    # ── skip data outside market hours (stocks only) ───────────────

    symbol, trade_for, execution_mode = parse_args()
    # … rest of handler unchanged …
    symbol, trade_for, execution_mode = parse_args()
    minute = datetime.now(config._UTC).minute
    print(f'Glorious Response: {data}')
    print(data.timestamp)
    print(datetime.now(config._UTC).minute)
    print("HI from websocket")
    count = 0

    if new_interval:
    #    print("New interval detected")
    #    if trade_type == "stocks" and is_market_open():
    #        trade.stock_evaluation(thresholds,"",symbol,"paper-trade", barset)
    #    elif trade_type == "crypto":
    #        trade.crypto_evaluation(thresholds,"",symbol,"paper-trade",barset)
    #    # ... record bar, reset accumulators, set last_bar_wall_clock ...
        last_bar_wall_clock = datetime.now(config._UTC)
        current_interval = data.timestamp.minute // 15
        #barset = pd.concat([barset, new_row])
        #print(data)
        #open_price, high, low, close, volume, trade_count, vwap = new_row['open'], new_row['high'], new_row['low'], new_row['close'], new_row['volume'], new_row['trade_count'], new_row['vwap']
        volume = 0
        trade_count = 0
        #open_price,high,low,close,volume,trade_count,vwap = 0.0,0.0,0.0,0.0,0.0,0.0,0.0
        high = data.open
        low = data.low
        open_price = data.open
        new_interval = False


    high = max(high, data.high)
    low = min(low, data.low)
    #close = data.close
    volume += data.volume
    trade_count += data.trade_count
    vwap = data.vwap
    print(last_bar_timestamp)
    print(f'New Interval: {new_interval}')
    print(high,low,close,volume,trade_count,vwap)
    async with bar_lock:
        print("hi bar lockinnn")
        # Accumulate into current bar
        high = max(high, data.high)
        low = min(low, data.low)
        close = data.close
        volume += data.volume
        trade_count += data.trade_count
        vwap = data.vwap

        # Open a new bar when interval changes
        current_interval = data.timestamp.minute // 15
        #global thresholds
        #print(f'New Interval: {new_interval}')

async def crypto_bar_check():
    symbol, trade_for, execution_mode = parse_args()
    print(f"TRADE TYPE: {execution_mode}")
    global last_bar_timestamp, last_bar_wall_clock, last_bar_interval, vwap, barset,new_interval
    while True:
        #print("cuh")
        await asyncio.sleep(30)
        elapsed = (datetime.now(config._UTC) - last_bar_wall_clock).total_seconds()
        if elapsed >= 900 or datetime.now().minute in [0,15,30,45] and not elapsed < 60:
            print()
            timestamp, o, h, l, c, v, trade_count, vwap = crypto_query.get_crypto_klines_market_data(symbol,config.timeframe_file_name,1)
            #print(barset)
            print(symbol,timestamp,o,h,l,c,v)
            idx = pd.MultiIndex.from_tuples([(symbol, timestamp)], names=['symbol', 'timestamp'])
            new_bar = pd.DataFrame({
                "open": o, "high": h, "low": l, "close": c,
                "volume": v, "trade_count": trade_count, "vwap": vwap
            }, index=idx)

            #bars.append(new_bar)
            barset = pd.concat([barset,new_bar], ignore_index=False)
            last_bar_wall_clock = datetime.now(config._UTC)
            last_bar_timestamp = last_bar_wall_clock
            print(new_bar)
            print(barset)
            print("Running crypto trade evaluation")
            trade.crypto_evaluation(thresholds,"",symbol,execution_mode, barset, config.timeframe, None)
    #print()

async def bar_time_check():
    global last_bar_timestamp, last_bar_wall_clock, last_bar_interval, high,low,close,volume,trade_count, vwap, barset, open_price, new_interval
    # Module-level
    print("Checking bar")
    symbol, trade_for, execution_mode = parse_args()
    #bar_lock = asyncio.Lock()
    """Every 30s, check if a bar has been open 15+ minutes and close it."""
    while True:
        await asyncio.sleep(30)
        elapsed = (datetime.now(config._UTC) - last_bar_wall_clock).total_seconds()
        async with bar_lock:
            print("Bar Lock async")
            if last_bar_timestamp is None:
                last_bar_timestamp = datetime.now(config._UTC)
            print(f"Elapsed: {elapsed}, Last Bar Wall Clock: {last_bar_wall_clock}")
            print()
            if elapsed >= 900 or datetime.now().minute in [0,15,30,45] and not elapsed < 60:
                frame = {}
                new_row = pd.DataFrame()
                last_bar_timestamp = datetime.now(config._UTC)
                print("Exceeded timeframe, recording current bar and starting new bar")
                # Record the completed bar
                frame = {
                    'open': float(open_price),
                    'high': float(high),
                    'low': float(low),
                    'close': float(close),
                    'volume': float(volume),
                    'trade_count': float(trade_count),
                    'vwap': float(vwap),
                }
                idx = pd.MultiIndex.from_tuples([(symbol, last_bar_timestamp)],
                                                names=['symbol', 'timestamp'])
                new_row = pd.DataFrame([frame], index=idx)
                print(f'NEW ROW: {new_row}\n\n\n\n{frame}\n\n\n\n')
                barset = pd.concat([barset, new_row])

                # Analyze Trade efficacy
                if trade_for == "stocks" and is_market_open():
                    trade.stock_evaluation(thresholds,"",symbol,trade_for, barset, config.timeframe, None)
                elif trade_for == "crypto":
                    trade.crypto_evaluation(thresholds,"",symbol,trade_for,barset, config.timeframe, None)

                # Reset for the next bar
                open_price = float(new_row['close'].values[-1])
                high = float(new_row['close'].values[-1])
                low = float(new_row['close'].values[-1])
                close = float(new_row['close'].values[-1])
                volume = 0
                trade_count = 0
                vwap = float(new_row['vwap'].values[-1])
                last_bar_wall_clock = datetime.now(config._UTC)
                last_bar_timestamp = last_bar_wall_clock
                print(barset)
                new_interval = True
                new_row = pd.DataFrame() # clear residual rows
                frame = {}
                # last_bar_timestamp stays — it's the timestamp to attach to this closed bar


def main():
    trials = []

    symbol, trade_for, execution_mode= parse_args()
    config.stock_symbol = symbol
    # loop over generational population test
    safe_symbol = get_safe_symbol(symbol)
    beginning_generation = get_generation_length(safe_symbol)

    if execution_mode == "genetic-test":
        if not os.path.exists('populations/genesis.json'):
            genetic_testing.population_genesis(config.max_population)

        #print(trade_for)
        request_params,bars = "",""
        if trade_for == "crypto":
            #print("getting crypto")
            request_params, bars = get_crypto_bars_once(symbol,[config.start_year, config.start_month, config.start_day],[config.end_year, config.end_month, config.end_day])
        elif trade_for == "stocks":
            #print("getting stocks")
            request_params, bars = get_stock_bars_once(symbol,[config.start_year, config.start_month, config.start_day],[config.end_year, config.end_month, config.end_day])
        else:
            print("Choose a market.")
        print(symbol,[config.start_year, config.start_month, config.start_day],[config.end_year, config.end_month, config.end_day])
        if request_params == "" or bars == "":
            print("Did not receive market data.")

        #print(f"Generation length: {beginning_generation}")

        for generation in range(config.max_generations):
            #print(generation)
            #print(f'Starting Generation: {generation}')
            #print(f"Symbol: {symbol}")
            #print(symbol,generation,config.max_population,request_params,bars)
            fitness_average, top_performers, average_profit, diversity = population_test(symbol, generation, config.max_population, request_params, bars,trade_for)
            trials.append({"fitness_average":fitness_average, "top_performers":top_performers, "profit_average": average_profit, "diversity":diversity})
        genetic_testing.graph_fitness_performance_by_generation(safe_symbol, trials)
        get_top_dog(symbol)

    elif execution_mode == "forward-test":
        if not os.path.isfile(f'populations/generations/{config.timeframe_file_name}-{safe_symbol}/top_dog.json'):
            get_top_dog(symbol)
        test_top_dog(symbol,trade_for,execution_mode)


    elif execution_mode == "paper-trade":
        #print("paypuh trade")
        #print(trade_for)
        wss_client = ""
        global barset
        bars = ""
        request_params = ""


        global last_bar_timestamp, last_bar_wall_clock, last_bar_interval, high,low,close,volume,trade_count,vwap, open_price, new_interval

        paper=True #enables paper trading
        if trade_for == "stocks":
            wss_client = StockDataStream(config.api_key, config.secret_key)
            request_params = StockBarsRequest(
                                    symbol_or_symbols=symbol,
                                    timeframe=config.timeframe,
                                    start=datetime.now(config._UTC) + timedelta(days=-90),
                                    end=datetime.now(config._UTC) + timedelta(minutes=-15) # bitch ass alpaca can't just send u the offset date instead of erroring
                                )
            bars = stock_client.get_stock_bars(request_params)
            barset = bars.df
            #trading_client = TradingClient(config.api_key, config.secret_key, paper=paper)
            wss_client = StockDataStream(config.api_key, config.secret_key)
        elif trade_for == "crypto":
            request_params = CryptoBarsRequest(
                                    symbol_or_symbols=symbol,
                                    timeframe=config.timeframe,
                                    start=datetime.now(config._UTC) + timedelta(days=-90),
                                    end=datetime.now(config._UTC) + timedelta(minutes=-15) # bitch ass alpaca can't just send u the offset date instead of erroring
                                )
            bars = crypto_client.get_crypto_bars(request_params)
            barset = bars.df
            wss_client = CryptoDataStream(config.api_key, config.secret_key)


        last_bar = barset.tail(1)
        #print(f"LAST BAR: {last_bar}")
        #print(barset)
        high = last_bar['close'].values[0]
        low = last_bar['close'].values[0]
        close = last_bar['close'].values[0]
        #volume = last_bar['volume'].values[0]
        open_price = last_bar['close'].values[0]
        #trade_count = last_bar['trade_count'].values[0]
        vwap = last_bar['vwap'].values[0]
        #print(high,low,close,volume,open_price,trade_count)
        trading_client = TradingClient(config.api_key, config.secret_key, paper=paper)
        new_interval = True
        #wss_client.subscribe_bars(stock_data_handler, symbol)
        #print(trade.get_active_orders(trading_client,symbol))
        global thresholds
        if thresholds == {}:
            if config.champion == "" or config.champion == {}:
                print ("Add a champion.")
                return
        thresholds = get_top_dog_dna(safe_symbol)

        # we can just push the data every x mins with crypto data api as a new bar, so in the case of crypto, 
        # we'll query that way, every 15 mins for example
        
        #trade.trade_evaluation(request_params,bars,symbol,thresholds, "",config.new_config(),"paper-trade")
        # Before wss_client.run():
        #async def _run():
        #    # Check every 30 seconds
        #    asyncio.get_event_loop().call_scheduled(30, lambda: #check_and_close_bar(symbol, trade_type))
        #    wss_client.run()

  
        
        # fuck alpaca trading shi its bad I have to find another broker. 
        # Until then it seems like Crypto Data API will do
        if trade_for == "crypto":
        #crypto_bar_check
            def _run_timer():
                print("Running timer")
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(crypto_bar_check())

                
        asyncio.run(_run_timer())
        #print(f"we also running wss client, {wss_client}")
        #wss_client.run()
        #wss_client.subscribe_daily_bars(stock_data_handler,"XRP/USD")


        #wss_client.run()
        #trade.get_active_orders(trading_client,symbol)
        #print(f'Generation {generation} complete, beginning generation {generation+1}')
    # extract top 30% scores
    # allow fitness score to dictate breeding chance
    # pair breeding to create 2 offspring, doubling viable population
    # fill rest of max population with random genetics for diversity

    #genetic_testing.fitness_evaluation()
    #
main()
