from alpaca.data.requests import CryptoBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.data import CryptoHistoricalDataClient, StockBarsRequest, StockHistoricalDataClient, OptionHistoricalDataClient
from datetime import datetime
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import trade
import config
import logging
import genetic_testing
import os
import json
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

def parse_args():
    """Parse CLI arguments: python main.py [SYMBOL]"""
    symbol = sys.argv[2] if len(sys.argv) > 2 else config.stock_symbol
    action = sys.argv[1] if len(sys.argv) > 1 else "forward-test" #genetic_backtest #backtest #forward_test
    # Auto-detect: crypto symbols use "/" format (e.g., ETH/USD)
    if "/" in symbol:
        trade_type = "crypto"
    else:
        trade_type = "stocks"
    return symbol, trade_type, action

# Backtest logger → backtest.log (date range + symbol based)
def get_backtest_logger(symbol):
    """Create a backtest logger with a filename based on the date range and symbol."""
    logger = logging.getLogger("backtest-logger")
    logger.setLevel(logging.DEBUG)
    # Remove any existing handlers to avoid duplicates on repeated calls
    logger.handlers.clear()
    now = f'{datetime.now().hour}:{datetime.now().minute}'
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

def calculateVolume(frame, window=20):
    avg = frame.volume.rolling(window=window).mean()
    return frame.volume / avg

def calculateMovingAverages(frame, window=5, ema_fast=10, ema_slow=200):
    sma = frame.close.rolling(window=window).mean()
    #print("SMA",sma)
    ema = frame.close.ewm(span=window).mean()
    cma = frame.close.expanding().mean()
    ten_ema = frame.close.ewm(span=ema_fast).mean()
    prev_ten_ema = ten_ema.shift(1)
    twenty_ema = frame.close.ewm(span=20).mean()
    prev_twenty_ema = twenty_ema.shift(1)
    fifty_ema = frame.close.ewm(span=50).mean()
    prev_fifty_ema = fifty_ema.shift(1)
    two_hundred_ema = frame.close.ewm(span=ema_slow).mean()
    return sma, ema, cma, ten_ema, prev_ten_ema, twenty_ema, prev_twenty_ema, fifty_ema, prev_fifty_ema, two_hundred_ema

def calculateRSI(frame, period=14):
    delta = frame.close.diff()
    gain = delta.where(delta > 0, 0)
    loss = (-delta).where(delta < 0, 0)
    avg_gain = gain.rolling(window=period).mean()
    avg_loss = loss.rolling(window=period).mean()
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

def calculateMACD(frame, fast=12, slow=26, signal=9):
    ema_fast = frame.close.ewm(span=fast).mean()
    ema_slow = frame.close.ewm(span=slow).mean()
    macd = ema_fast - ema_slow
    signal_line = macd.ewm(span=signal).mean()
    histogram = macd - signal_line
    #print(type(macd),type(signal_line),type(histogram))
    return macd, signal_line, histogram

def calculateBollingerBands(frame, period=20, num_std=2):
    sma = frame.close.rolling(window=period).mean()
    std = frame.close.rolling(window=period).std()
    upper = sma + (std * num_std)
    lower = sma - (std * num_std)
    distance = (upper - lower) # distance between the high and lows of bollinger
    median_distance_from_upper = (upper - frame.close)
    median_distance_from_lower = (frame.close - lower)
    bandwidth = (distance / sma) * 100
    bandwidth_max = bandwidth.max()
    bandwidth_min = bandwidth.min()
    bandwidth_avg = bandwidth.mean()
    sma_position = ((frame.close - lower)/(upper - lower) * 100) # percentage based on if closer to high or low band
    return upper, sma, lower, distance, median_distance_from_upper, median_distance_from_lower, bandwidth, bandwidth_max, bandwidth_min, bandwidth_avg, sma_position

# Average True Range
def calculateATR(frame, period=14):
    high_low = frame.high - frame.low
    high_close = (frame.high - frame.close.shift()).abs()
    low_close = (frame.low - frame.close.shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    atr = tr.rolling(window=period).mean()
    return (atr / frame.close) * 100

def backtest(request_params, bars, symbol, thresholds, genetic_test_file, state):
    if thresholds == "":
        thresholds = config.indicator_thresholds
    #test_logger = get_backtest_logger(symbol)

    tf_str = str(request_params.timeframe)  # e.g., '1 Day'

    periods = config.period_map.get(tf_str, config.period_map[config.period])
    volume = calculateVolume(bars.df, window=periods["volume"])
    rsi = calculateRSI(bars.df, period=periods["rsi"])
    macd, macd_signal, macd_hist = calculateMACD(bars.df, periods["macd_fast"], periods["macd_slow"], periods["macd_signal"])
    bb_upper, bb_mid, bb_lower, bb_distance, bb_median_distance_from_upper, bb_median_distance_from_lower, bb_bandwidth, bb_bandwidth_max, bb_bandwidth_min, bb_bandwidth_avg, bb_sma_position = calculateBollingerBands(bars.df, period=periods["bb"])
    atr = calculateATR(bars.df, period=periods["atr"])
    sma, ema, cma, ten_ema, ten_prev_ema, twenty_ema, prev_twenty_ema, fifty_ema, prev_fifty_ema, two_hundred_ema = calculateMovingAverages(bars.df, window=periods["sma"],
    ema_fast=periods.get("ema_fast", 10),
    ema_slow=periods.get("ema_slow", 200))

    # Print daily indicator values one-by-one for backtesting

## Lets try to vectorize this instead...
# Before the loop - extract all indicators into a DataFrame once
    timestamps = bars.df.index.get_level_values('timestamp').unique()
    df = pd.DataFrame(index=timestamps)
    df['id'] = thresholds['id']
    df['open'] = bars.df.xs(symbol, level='symbol')['open']
    df['close'] = bars.df.xs(symbol, level='symbol')['close']
    df['high'] = bars.df.xs(symbol, level='symbol')['high']
    df['low'] = bars.df.xs(symbol, level='symbol')['low']
    df['rsi'] = rsi[symbol]
    df['macd'] = macd[symbol]
    df['macd_signal'] = macd_signal[symbol]
    df['macd_hist'] = macd_hist[symbol]
    df['macd_prev'] = macd[symbol].shift(1)        # replaces lines 141-146
    df['macd_sig_prev'] = macd_signal[symbol].shift(1)
    df['macd_hist_prev'] = macd_hist[symbol].shift(1)
    df['bb_upper'] = bb_upper[symbol]
    df['bb_middle'] = bb_mid[symbol]
    df['bb_lower'] = bb_lower[symbol]
    df['bb_sma_pos'] = bb_sma_position[symbol]
    df['bb_bandwidth'] = bb_bandwidth[symbol]
    df['bb_bandwidth_avg'] = bb_bandwidth_avg
    df['atr'] = atr[symbol]
    df['volume'] = volume[symbol]
    df['ema'] = ema[symbol]
    df['cma'] = cma[symbol]
    df['ten_ema'] = ten_ema[symbol]
    df['twenty_ema'] = twenty_ema[symbol]
    df['fifty_ema'] = fifty_ema[symbol]
    df['two_hundred_ema'] = two_hundred_ema[symbol]
    df['sma'] = sma[symbol]

    # Returns - already vectorized with shift
    close = df['close']

    df['ret_1d'] = (close - close.shift(1)) / close.shift(1) * 100
    df['ret_3d'] = (close - close.shift(3)) / close.shift(3) * 100
    df['ret_5d'] = (close - close.shift(5)) / close.shift(5) * 100

    trend_t = thresholds
    dev_smooth_window = periods.get("ema_dev_smooth", 10)
    raw_ema_dev = df['ten_ema'].sub(df['two_hundred_ema']).abs() / df['two_hundred_ema'].abs() * 100
    ema_dev = raw_ema_dev.rolling(window=dev_smooth_window).mean()
    #ema_dev = df['ten_ema'].sub(df['two_hundred_ema']).abs() / df['two_hundred_ema'].abs() * 100

    conditions = [
        df['ret_1d'].abs() >= trend_t['ret_1d_strong'],
        df['ret_3d'].abs() >= trend_t['ret_3d_strong'],
        df['ret_3d'].abs() >= trend_t['ret_3d_mild'],
        df['ret_5d'].abs() >= trend_t['ret_5d_mild'],
        df['ten_ema'] > df['twenty_ema'],
        df['ten_ema'] < df['twenty_ema'],
        ema_dev < trend_t['ema_deviation'],
    ]
    choices = [
        np.where(df['ret_1d'] > 0, 'STRONG UPTREND', 'STRONG DOWNTREND'),
        np.where(df['ret_3d'] > 0, 'STRONG UPTREND', 'STRONG DOWNTREND'),
        np.where(df['ret_3d'] > 0, 'UPTREND', 'DOWNTREND'),
        np.where(df['ret_5d'] > 0, 'UPTREND', 'DOWNTREND'),
        'UPTREND',
        'DOWNTREND',
        'RANGING',
    ]
    # np.select picks first matching condition; need direction for STRONG cases
    positions = pd.Series('RANGING', index=df.index)
    positions[df['ret_1d'].abs() >= trend_t['ret_1d_strong']] = np.where(df['ret_1d'] > 0, 'STRONG UPTREND', 'STRONG DOWNTREND')
    positions[(df['ret_1d'].abs() < trend_t['ret_1d_strong']) & (df['ret_3d'].abs() >= trend_t['ret_3d_strong'])] = np.where(df['ret_3d'] > 0, 'STRONG UPTREND', 'STRONG DOWNTREND')
    positions[(df['ret_3d'].abs() < trend_t['ret_3d_strong']) & (df['ret_3d'].abs() >= trend_t['ret_3d_mild'])] = np.where(df['ret_3d'] > 0, 'UPTREND', 'DOWNTREND')
    positions[(df['ret_5d'].abs() < trend_t['ret_5d_mild']) & (df['ret_5d'].abs() >= trend_t['ret_5d_mild'])] = np.where(df['ret_5d'] > 0, 'UPTREND', 'DOWNTREND')
    positions[(df['ten_ema'] > df['twenty_ema']) & ~(df['ret_1d'].abs() >= trend_t['ret_1d_strong']) & ~(df['ret_3d'].abs() >= trend_t['ret_3d_strong']) & ~(df['ret_3d'].abs() >= trend_t['ret_3d_mild']) & ~(df['ret_5d'].abs() >= trend_t['ret_5d_mild'])] = 'UPTREND'
    positions[(df['ten_ema'] < df['twenty_ema']) & ~(df['ret_1d'].abs() >= trend_t['ret_1d_strong']) & ~(df['ret_3d'].abs() >= trend_t['ret_3d_strong']) & ~(df['ret_3d'].abs() >= trend_t['ret_3d_mild']) & ~(df['ret_5d'].abs() >= trend_t['ret_5d_mild'])] = 'DOWNTREND'
    positions[ema_dev < trend_t['ema_deviation']] = 'RANGING'
    df['position'] = positions

    # Vectorized RSI Scoring
    rsi_t = thresholds
    rsi_trend_score = pd.Series(0.0, index=df.index)

    mask_uptrend = df['position'].isin(('STRONG UPTREND', 'UPTREND'))
    rsi_trend_score[mask_uptrend] += np.select([
        df.loc[mask_uptrend, 'rsi'] > rsi_t['rsi_ob_uptrend'],
        df.loc[mask_uptrend, 'rsi'] > rsi_t['rsi_bull_uptrend'],
        df.loc[mask_uptrend, 'rsi'] > rsi_t['rsi_osc_uptrend'],
    ], [-2, -1, 0], default=np.where(
        df.loc[mask_uptrend, 'rsi'] > rsi_t['rsi_os_uptrend'], 2, 2
    ))

    mask_downtrend = df['position'].isin(('STRONG DOWNTREND', 'DOWNTREND'))
    rsi_trend_score[mask_downtrend] += np.select([
        df.loc[mask_downtrend, 'rsi'] > rsi_t['rsi_ob_downtrend'],
        df.loc[mask_downtrend, 'rsi'] > rsi_t['rsi_bear_downtrend'],
        df.loc[mask_downtrend, 'rsi'] > rsi_t['rsi_osc_downtrend'],
    ], [-2, -1, 0], default=np.where(
        df.loc[mask_downtrend, 'rsi'] > rsi_t['rsi_os_downtrend'], 2, 2
    ))

    mask_range = df['position'] == 'RANGING'
    rsi_trend_score[mask_range] += np.select([
        df.loc[mask_range, 'rsi'] > rsi_t['rsi_ob_range'],
        df.loc[mask_range, 'rsi'] > rsi_t['rsi_bull_range'],
        df.loc[mask_range, 'rsi'] > rsi_t['rsi_osc_range'],
    ], [-2, -1, 0], default=np.where(
        df.loc[mask_range, 'rsi'] > rsi_t['rsi_os_range'], 2, 2
    ))
    df['trend_score'] = rsi_trend_score

    # Vectorized BB Volume ATR MACD
    bb_t = thresholds
    vol_t = thresholds
    atr_t = thresholds

    volatility_score = pd.Series(0.0, index=df.index)

    # BB upper touch
    volatility_score += np.select([
        df['bb_sma_pos'] >= bb_t['bb_touch_upper'],
        df['bb_sma_pos'] >= bb_t['bb_approach_upper']
    ], [1, 0.5], default=0)

    # BB lower touch
    volatility_score += np.select([
        df['bb_sma_pos'] <= bb_t['bb_touch_lower'],
        df['bb_sma_pos'] <= bb_t['bb_approach_lower']
    ], [1, 0.5], default=0)

    # BB outside band
    volatility_score += np.where((df['sma'] > df['bb_upper']) | (df['bb_sma_pos'] > 100), 2, 0)
    volatility_score -= np.where((df['sma'] < df['bb_lower']) | (df['bb_sma_pos'] < 0), 2, 0)

    # BB bandwidth
    bw_dev = (df['bb_bandwidth'] - df['bb_bandwidth_avg']) / df['bb_bandwidth_avg'] * 100
    volatility_score += np.where(bw_dev < bb_t['bb_bw_squeeze'], -1, 0)
    volatility_score += np.where(bw_dev > bb_t['bb_bw_surge'], 1, 0)
    volatility_score += np.where((bw_dev >= bb_t['bb_bw_squeeze']) & (bw_dev <= bb_t['bb_bw_surge']) & (bw_dev < 0), -1, 0)
    volatility_score += np.where((bw_dev >= bb_t['bb_bw_squeeze']) & (bw_dev <= bb_t['bb_bw_surge']) & (bw_dev > 0), 1, 0)

    # ATR
    volatility_score += np.where(df['atr'] > atr_t['atr_high'], 1, 0)
    volatility_score += np.where(df['atr'] < atr_t['atr_low'], -1, 0)

    # MACD crosses
    volatility_score += np.where((df['macd_signal'] <= df['macd']) & (df['macd_sig_prev'] >= df['macd_prev']), 1, 0)
    volatility_score += np.where((df['macd_signal'] >= df['macd']) & (df['macd_sig_prev'] <= df['macd_prev']), -1, 0)
    volatility_score += np.where((df['macd'] > 0) & (df['macd_prev'] < 0), 1, 0)
    volatility_score += np.where((df['macd'] < 0) & (df['macd_prev'] > 0), -1, 0)

    df['volatility_score'] = volatility_score

    # Volume score
    vol_score_final = np.where(df['volume'] >= vol_t['vol_high'], 1,
                        np.where(df['volume'] < vol_t['vol_neutral'], -1, 0))
    df['volume_score'] = vol_score_final

    # Trend score from position
    trend_score = np.select([
        df['position'] == 'STRONG UPTREND',
        df['position'] == 'UPTREND',
        df['position'] == 'RANGING',
        df['position'] == 'DOWNTREND',
        df['position'] == 'STRONG DOWNTREND',
    ], [2, 1, 0, -1, -2], default=0).astype(float)

    # Trade score
    df['trade_score'] = trend_score + rsi_trend_score + (df['volatility_score'] * 0.5) + df['volume_score']

    # Final action
    score_t = thresholds
    df['action'] = np.select([
        df['trade_score'] >= score_t['strong_buy'],
        df['trade_score'] >= score_t['buy'],
        df['trade_score'] <= score_t['strong_sell'],
        df['trade_score'] <= score_t['sell'],
    ], ['STRONG BUY', 'BUY', 'STRONG SELL', 'SELL'], default='HOLD')

    #for ts in bars.df.index.get_level_values('timestamp').unique():
    #    print(f"bye {ts}")
    #in_position = False
    log_lines = []  # batch logging
    #    log_lines.append(f"Beginning trading on the following specimen: {thresholds}")


    # check if there are any stop loss or take profits to fulfill

    for row in df.itertuples():
        #print(state.trade_ledger)
        #print(f"hi {ts}")
        #import pandas
        #state_ledger_np = pandas.DataFrame(state.trade_ledger)
        #print(state_ledger_np)
        #print(row.id)
        ts = row.Index

        date = ts.date()
        action = row.action
        open = row.open
        high = row.high
        #print(date, row.action, open)
        # SL/TP check — iterate active trades in-place, zero allocations
        for tid in list(state.txid):
            t = state.trade_ledger[tid]
            if t["stop_loss"] >= open:
                print(f'{date} stop loss: {tid}, value: {t["stop_loss"]}, open: {open}')
                # Close the trade — removes from txid and ledger
                state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, _ = \
                    trade.backtest_trade(symbol, open, "STRONG SELL", date, tid, state)
                state.txid.remove(tid)
            elif t["take_profit"] <= open:
                print(f'{date} take profit: {tid}, value: {t["take_profit"]}, open: {open}')
                state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, _ = \
                    trade.backtest_trade(symbol, open, "STRONG SELL", date, tid, state)
                state.txid.remove(tid)
            '''
                            # gotta check s/l and t/p
                    try:
                        stop_loss = {tid: t["stop_loss"] for tid, t in state.trade_ledger.items() if t["stop_loss"] >= open}
                        take_profit = {tid: t["take_profit"] for tid, t in state.trade_ledger.items() if t["take_profit"] <= open}
                        #print(f'Stop Loss: {stop_loss}\nTake Profit: {take_profit}\n Open: {open}\n\n\n\n') #gotta get these variables
                        for tid, sl_value in stop_loss.items():
                            # compare the set stop loss to our current open, if stop loss is $80.50 and open is $80.00, it should trigger
                            print(f'{date} stop loss: {tid}, value: {sl_value}, open: {open}')
                            #state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, trade_id = #trade.backtest_trade(symbol, open, "STRONG SELL", date, tid, state)
                        for tid, tp_value in take_profit.items():
                            # compare the set take profit to our current open, if take profit is $80.00 and open is $80.01, it should trigger
                            print(f'{date} take profit: {tid}, value: {tp_value}, open: {open}')
                            #action = "STRONG SELL"
                            #state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, trade_id = #trade.backtest_trade(symbol, open, "STRONG SELL", date, tid, state)
                    except:
                        pass

            '''




        if action == "STRONG BUY":
            state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, trade_id = trade.backtest_trade(symbol, open, action, date, None, state)
            if trade_id is not None:
                #log_lines.append(f"BUY DETECTED FOR {state.txid}, {state.balance}")
                state.txid.append(trade_id)
            #in_position = True
        elif action == "STRONG SELL" and len(state.txid) > 0:
            state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, trade_id = trade.backtest_trade(symbol, open, action, date, state.txid[0], state)
            state.txid.pop(0)  # ← remove the closed trade from the FIFO queue
            #log_lines.append(f"SELL DETECTED FOR {state.txid}, {state.balance}")
            #in_position = False

    if len(state.trade_ledger) > 0:
        wins, losses, active, win_count, loss_count, win_rate, total_win_amount, total_loss_amount = trade.get_trade_data(state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran)

        #trade.record_trial_run(wins, losses, active, win_count, loss_count, win_rate, total_win_amount, total_loss_amount, thresholds, state)

        if genetic_test_file != "":
            trade.record_specimen_run(wins, losses, active, win_count, loss_count, win_rate, total_win_amount, total_loss_amount, thresholds, state, genetic_test_file)
        else:
            trade.print_trade_summary(wins, losses, active, win_count, loss_count, win_rate, total_win_amount, total_loss_amount, state)

    #test_logger.info(f'{thresholds['id']} complete?')
    #log_lines.append("==============================")
    #log_lines.append(f"\n{'='*50}")
    #log_lines.append(f"Date: {date}")
    #print(idx,row)
    #log_lines.append(f"OHLC: O={row.open:.2f} H={row.high:.2f} L={row.low:.2f} C={row.close:.2f} | Vol={row.volume}")
    #log_lines.append(f"TRADE SCORE: {row['trade_score']}")
    #log_lines.append(f"TREND SCORE: {row['trend_score']}")
    #log_lines.append(f"VOLUME SCORE: {row['volume_score']}")
    #log_lines.append(f"VOLATILITY SCORE: {row['volatility_score']}")
    #log_lines.append(f"SMA: {row['sma']:.4f} | EMA: {row['ema']:.4f} | CMA: {row['cma']:.4f} | 10 EMA: {row['ten_ema']:.4f} | 20 EMA: {row['twenty_ema']:.4f} | 50 EMA: {row['fifty_ema']:.4f} | 200 EMA: {row['two_hundred_ema']:.4f}")
    #log_lines.append(f"BB:  U={row['bb_upper']:.4f} M={row['bb_middle']:.4f} L={row['bb_lower']:.4f}")
    #log_lines.append(f"TREND MOVEMENT: {row['position']}")
    #log_lines.append(f"RSI: {row['rsi']:.4f}")
    #log_lines.append(f"MACD: {row['macd']:.4f} | Signal: {row['macd_signal']:.4f} | Hist: {row['macd_hist']:.4f}")
    #log_lines.append(f"ATR: {row['atr']:.4f}")
    #log_lines.append(f"VOLUME: {row['volume']:.4f}")
    #log_lines.append(f"Action to Take: {action}")
    #log_lines.append(f"Active Trades: {len(state.txid)}")
    ## Write all logs at once
    #test_logger.info('\n'.join(log_lines))
        #log_lines.append(line)
        #

def stock_backtest(thresholds,genetic_test_file,symbol):
    #### SYMBOL ####
    dailyValues = {"time":[],}
    print(config.timeframe)
    request_params = StockBarsRequest(
                            symbol_or_symbols=[symbol],
                            timeframe=config.timeframe,
                            start=datetime(config.start_year, config.start_month, config.start_day),
                            end=datetime(config.end_year, config.end_month, config.end_day)
                     )
    state = new_config()

    bars = stock_client.get_stock_bars(request_params)
    # convert to dataframe
    backtest(request_params, bars, symbol, thresholds, genetic_test_file,state)



def crypto_backtest(thresholds,genetic_test_file,symbol):
    #### SYMBOL ####
    dailyValues = {"time":[],}

    request_params = CryptoBarsRequest(
                            symbol_or_symbols=[symbol],
                            timeframe=config.timeframe,
                            start=datetime(config.start_year, config.start_month, config.start_day),
                            end=datetime(config.end_year, config.end_month, config.end_day)
                     )
    state = new_config()

    bars = crypto_client.get_crypto_bars(request_params)
    # convert to dataframe
    backtest(request_params,bars,symbol,thresholds, genetic_test_file,state)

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

    rsi = calculateRSI(bars.df, period=periods["rsi"])
    macd, macd_signal, macd_hist = calculateMACD(bars.df, periods["macd_fast"], periods["macd_slow"], periods["macd_signal"])
    bb_upper, bb_mid, bb_lower, bb_distance, bb_median_distance_from_upper, bb_median_distance_from_lower, bb_bandwidth, bb_bandwidth_max, bb_bandwidth_min, bb_bandwidth_avg, bb_sma_position = calculateBollingerBands(bars.df, period=periods["bb"])
    atr = calculateATR(bars.df, period=periods["atr"])
    sma, ema, cma, ten_ema, ten_prev_ema, twenty_ema, prev_twenty_ema, fifty_ema, prev_fifty_ema, two_hundred_ema = calculateMovingAverages(bars.df, window=periods["sma"])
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

def get_stock_bars_once(symbol):
    request_params = StockBarsRequest(
                            symbol_or_symbols=[symbol],
                            timeframe=config.timeframe,
                            start=datetime(config.start_year, config.start_month, config.start_day),
                            end=datetime(config.end_year, config.end_month, config.end_day)
                     )


    bars = stock_client.get_stock_bars(request_params)
    return request_params, bars

def get_crypto_bars_once(symbol):
    request_params = CryptoBarsRequest(
                            symbol_or_symbols=[symbol],
                            timeframe=config.timeframe,
                            start=datetime(config.start_year, config.start_month, config.start_day),
                            end=datetime(config.end_year, config.end_month, config.end_day)
                     )


    bars = crypto_client.get_crypto_bars(request_params)
    return request_params, bars

def new_config():
    state = config.TradingState()
    state.reset()
    return state

def population_test(symbol, generation, max_population, request_params, bars):
    print("yo")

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
        print(population[0])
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
                    state_config = new_config()
                    futures.append(executor.submit(backtest, request_params, bars, symbol, specimen, trial_results_file, state_config))
                #print("iiiihS")
                # Wait for all to complete
                for future in futures:
                    future.result()

    if os.path.isfile(trial_results_file):
        print("Running csv fitness sorting")
        trade.sort_csv_by_fitness(trial_results_file)
        print("Recording Fitness Score Averages")
        df = pd.read_csv(trial_results_file)
        average_profit = df["profit"].mean()
        fitness_average = df["fitness_score"].mean()

        fitness_average, top_performers = genetic_testing.fitness_evaluation(trial_results_file, generation, safe_symbol, max_population)
        print(f"Fitness evaluation complete: {fitness_average} {top_performers}")
        return fitness_average, top_performers, average_profit, diversity

    else:
        print(f"No trades recorded for {symbol} — skipping sort.")

def get_safe_symbol(symbol):
    return symbol.replace("/", "_")

def test_top_dog(symbol,trade_type):
    print(trade_type)
    safe_symbol = get_safe_symbol(symbol)
    with open(f'populations/generations/{config.timeframe_file_name}-{safe_symbol}/top_dog.json') as top_dog:
        top_dog = json.load(top_dog)
        print(top_dog)
        if trade_type == "stocks":
            stock_backtest(top_dog,"",symbol)
        elif trade_type == "crypto":
            crypto_backtest(top_dog,"",symbol)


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

def main():
    trials = []

    symbol, trade_type, action = parse_args()
    config.stock_symbol = symbol
    # loop over generational population test
    safe_symbol = get_safe_symbol(symbol)
    beginning_generation = get_generation_length(safe_symbol)

    if action == "genetic-test":
        if not os.path.exists('populations/genesis.json'):
            genetic_testing.population_genesis(config.max_population)

        print(trade_type)
        request_params,bars = "",""
        if trade_type == "crypto":
            print("getting crypto")
            request_params, bars = get_crypto_bars_once(symbol)
        elif trade_type == "stocks":
            print("getting sotkcs")
            request_params, bars = get_stock_bars_once(symbol)
        else:
            print("Choose a market.")

        if request_params == "" or bars == "":
            print("Did not receive market data.")

        print(f"Generation length: {beginning_generation}")

        for generation in range(beginning_generation, config.max_generations):
            print(generation)
            print(f'Starting Generation: {generation}')
            print(f"Symbol: {symbol}")
            fitness_average, top_performers, average_profit, diversity = population_test(symbol, generation, config.max_population, request_params, bars)
            trials.append({"fitness_average":fitness_average, "top_performers":top_performers, "profit_average": average_profit, "diversity":diversity})
        genetic_testing.graph_fitness_performance_by_generation(safe_symbol, trials)
        get_top_dog(symbol)

    elif action == "forward-test":
        if not os.path.isfile(f'populations/generations/{config.timeframe_file_name}-{safe_symbol}/top_dog.json'):
            get_top_dog(symbol)
        test_top_dog(symbol,trade_type)

        #print(f'Generation {generation} complete, beginning generation {generation+1}')

    # extract top 30% scores
    # allow fitness score to dictate breeding chance
    # pair breeding to create 2 offspring, doubling viable population
    # fill rest of max population with random genetics for diversity

    #genetic_testing.fitness_evaluation()

main()
