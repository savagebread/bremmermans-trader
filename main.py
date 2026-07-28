from alpaca.data.requests import CryptoBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.data import CryptoHistoricalDataClient, StockBarsRequest, StockHistoricalDataClient, OptionHistoricalDataClient
from datetime import datetime
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import time
import trade
import config

crypto_client = CryptoHistoricalDataClient()
stock_client = StockHistoricalDataClient(config.api_key, config.secret_key)
option_client = OptionHistoricalDataClient(config.api_key, config.secret_key)

def calculateVolume(frame, window=20):
    return frame.volume.rolling(window=window).mean()

def calculateMovingAverages(frame, window=5):
    sma = frame.close.rolling(window=window).mean()
    #print("SMA",sma)
    ema = frame.close.ewm(span=window).mean()
    cma = frame.close.expanding().mean()
    ten_ema = frame.close.ewm(span=10).mean()
    prev_ten_ema = ten_ema.shift(1)
    twenty_ema = frame.close.ewm(span=20).mean()
    prev_twenty_ema = twenty_ema.shift(1)
    fifty_ema = frame.close.ewm(span=50).mean()
    prev_fifty_ema = fifty_ema.shift(1)
    two_hundred_ema = frame.close.ewm(span=200).mean()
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
    #print(f"Upper: {upper.iloc[-1]:.4f}")
    #print(f"SMA: {sma.iloc[-1]:.4f}")
    #print(f"Lower: {lower.iloc[-1]:.4f}")
    #print(f"Distance: {distance.iloc[-1]:.4f}")
    #print(f"Med Dist Upper: {median_distance_from_upper.iloc[-1]:.4f}")
    #print(f"Med Dist Lower: {median_distance_from_lower.iloc[-1]:.4f}")
    #print(f"Bandwidth: {bandwidth.iloc[-1]:.4f}")
    #print(f"BW Max: {bandwidth_max:.4f}")
    #print(f"BW Min: {bandwidth_min:.4f}")
    #print(f"BW Avg: {bandwidth_avg:.4f}")
    #print(f"SMA Position: {sma_position.iloc[-1]:.4f}")


    return upper, sma, lower, distance, median_distance_from_upper, median_distance_from_lower, bandwidth, bandwidth_max, bandwidth_min, bandwidth_avg, sma_position

# Average True Range
def calculateATR(frame, period=14):
    high_low = frame.high - frame.low
    high_close = (frame.high - frame.close.shift()).abs()
    low_close = (frame.low - frame.close.shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    atr = tr.rolling(window=period).mean()
    return (atr / frame.close) * 100

def backtest(request_params, bars, symbol):

    tf_str = str(request_params.timeframe)  # e.g., '1 Day'

    periods = config.period_map.get(tf_str, config.period_map[config.period])
    #close_value = bars.df.close
    volume = calculateVolume(bars.df, window=periods["volume"])
    rsi = calculateRSI(bars.df, period=periods["rsi"])
    macd, macd_signal, macd_hist = calculateMACD(bars.df, periods["macd_fast"], periods["macd_slow"], periods["macd_signal"])
    bb_upper, bb_mid, bb_lower, bb_distance, bb_median_distance_from_upper, bb_median_distance_from_lower, bb_bandwidth, bb_bandwidth_max, bb_bandwidth_min, bb_bandwidth_avg, bb_sma_position = calculateBollingerBands(bars.df, period=periods["bb"])
    atr = calculateATR(bars.df, period=periods["atr"])
    sma, ema, cma, ten_ema, ten_prev_ema, twenty_ema, prev_twenty_ema, fifty_ema, prev_fifty_ema, two_hundred_ema = calculateMovingAverages(bars.df, window=periods["sma"])
    # Print daily indicator values one-by-one for backtesting
    for ts in bars.df.index.get_level_values('timestamp').unique():
        #time.sleep(4)
        isItABuy = "No"
        row = bars.df.loc[(symbol, ts)]
        date = ts.date()

        #print(f"\n{'='*50}")
        #print(f"Date: {date}")
        #print(f"OHLC: O={row.open:.2f} H={row.high:.2f} L={row.low:.2f} C={row.close:.2f} | Vol={row.volume}")
       # print(type(macd),type(macd_signal),type(macd_hist))


       # print(macd.iloc[len(macd)-1])
        rsi_val = rsi[(symbol, ts)]
        macd_val = macd[(symbol, ts)]
        macd_sig_val = macd_signal[(symbol, ts)]
        macd_hist_val = macd_hist[(symbol, ts)]
        macd_prev_idx = macd.index[macd.index.get_loc((symbol, ts)) - 1]
        macd_sig_prev_idx = macd_signal.index[macd_signal.index.get_loc((symbol, ts)) - 1]
        macd_hist_prev_idx = macd_hist.index[macd_hist.index.get_loc((symbol, ts)) - 1]
        macd_prev_val = macd[macd_prev_idx] if macd_prev_idx in macd.index else macd_val
        macd_sig_prev_val = macd_signal[macd_sig_prev_idx] if macd_sig_prev_idx in macd_signal.index else macd_sig_val
        macd_hist_prev_val = macd_hist[macd_hist_prev_idx] if macd_hist_prev_idx in macd_hist.index else macd_hist_val
        volume_val = volume[(symbol,ts)]
       # print(f'MACD: {macd_val} | MACD HIST: {macd_hist_val} | MACD Signal: {macd_sig_val}')
       #print("MACD: ", macd, macd.iloc[len(macd)-1])
       # print("MACD: ",macd_val,macd_prev_val)
       # print("MACD HIST: ", macd_hist,macd_hist.iloc[len(macd_hist)-1])
       # print("MACD HIST: ", macd_hist_val, macd_hist_prev_val)
       # print("MACD SIGNAL: ", macd_signal, macd_signal.iloc[len(macd_signal)-1])
       # print("MACD SIGNAL: ", macd_sig_val, macd_sig_prev_val)
        bb_u = bb_upper[(symbol, ts)]
        bb_m = bb_mid[(symbol, ts)]
        bb_l = bb_lower[(symbol, ts)]
        bb_dist = bb_distance[(symbol, ts)]
        bb_med_dist_upper = bb_median_distance_from_upper[(symbol,ts)]
        bb_med_dist_lower = bb_median_distance_from_lower[(symbol,ts)]
        bb_bandwidth_val = bb_bandwidth[(symbol,ts)]
        bb_sma_pos = bb_sma_position[(symbol,ts)]
        atr_val = atr[(symbol, ts)]
        sma_val = sma[(symbol, ts)]
        ema_val = ema[(symbol, ts)]
        cma_val = cma[(symbol, ts)]
        ten_ema_val = ten_ema[(symbol,ts)]
        ten_prev_ema_val = ten_prev_ema[(symbol,ts)]
        twenty_ema_val = twenty_ema[(symbol,ts)]
        prev_twenty_ema_val = prev_twenty_ema[(symbol,ts)]
        fifty_ema_val = fifty_ema[(symbol,ts)]
        prev_fifty_ema_val = prev_fifty_ema[(symbol,ts)]
        two_hundred_ema_val = two_hundred_ema[(symbol,ts)]


        # Multi-timeframe momentum signals using .shift() to correctly handle trading-day gaps
        close_series = bars.df.close[symbol]  # single-symbol series for reliable shifting
        ret_1d = (row.close - close_series.shift(1)[ts]) / close_series.shift(1)[ts] * 100
        ret_3d = (row.close - close_series.shift(3)[ts]) / close_series.shift(3)[ts] * 100
        ret_5d = (row.close - close_series.shift(5)[ts]) / close_series.shift(5)[ts] * 100

        if any(np.isnan(v) for v in (rsi_val, macd_val, macd_sig_val, macd_hist_val, macd_prev_val, macd_sig_prev_val, macd_hist_prev_val,
                                      bb_u, bb_m, bb_l, bb_dist, bb_med_dist_upper, bb_med_dist_lower, bb_bandwidth_val, bb_bandwidth_max, bb_bandwidth_min, bb_bandwidth_avg, bb_sma_pos, atr_val,
                                      sma_val, ema_val, cma_val, ten_ema_val, ten_prev_ema_val, twenty_ema_val, prev_twenty_ema_val, fifty_ema_val, prev_fifty_ema_val, two_hundred_ema_val)):
            isItABuy = "unknown"

        if isItABuy != "unknown":
            global balance
            global profit
            global buys_ran
            global sells_ran
            global ledger
            balance = config.balance
            profit = config.profit
            buys_ran = config.buys_ran
            sells_ran = config.sells_ran
            ledger = config.ledger
            indicator_check = {
                "RSI": "NEUTRAL",
                "VOLUME": "NEUTRAL",
                "Trend Direction": "NEUTRAL",
                "BB Bandwidth": "NEUTRAL",
                "BB Outside Band" : False,
                "BB Touching Lower": False,
                "BB Touching Upper": False,
                "BB Volatility" : "NEUTRAL",
                "ATR": "NEUTRAL",
                "MACD": False,
                "TREND SCORE": 0,
                "VOLATILITY SCORE": 0,
                "VOLUME SCORE": 0,
                "TRADE SCORE": 0
            }

            # Check EMA Trends and Positions (moved before RSI so trend context is available)
            # #
            # #
            # #
            # #
            ema_deviation = abs(ten_ema_val - two_hundred_ema_val) / two_hundred_ema_val * 100

            # Fast momentum override: strong 1-day move = immediate trend flip
            if abs(ret_1d) >= 2.0:
                position = "STRONG UPTREND" if ret_1d > 0 else "STRONG DOWNTREND"
            elif abs(ret_3d) >= 2.5:
                position = "STRONG UPTREND" if ret_3d > 0 else "STRONG DOWNTREND"
            elif abs(ret_3d) >= 1.0:
                position = "UPTREND" if ret_3d > 0 else "DOWNTREND"
            elif abs(ret_5d) >= 1.0:
                position = "UPTREND" if ret_5d > 0 else "DOWNTREND"
            elif ten_ema_val > twenty_ema_val:
                position = "UPTREND"
            elif ten_ema_val < twenty_ema_val:
                position = "DOWNTREND"
            elif ema_deviation < 3.0:
                position = "RANGING"
            elif ten_ema_val > two_hundred_ema_val:
                position = "UPTREND"
            elif ten_ema_val < two_hundred_ema_val:
                position = "DOWNTREND"
            else:
                position = "RANGING"

            indicator_check["Trend Direction"] = position

            # score trends
            trend_direction = indicator_check["Trend Direction"]
            if trend_direction == "STRONG UPTREND":
                indicator_check["TREND SCORE"] += 2
            if trend_direction == "UPTREND":
                indicator_check["TREND SCORE"] += 1
            if trend_direction == "DOWNTREND":
                indicator_check["TREND SCORE"] -= 1
            if trend_direction == "STRONG DOWNTREND":
                indicator_check["TREND SCORE"] -= 2



            # Check RSI — context-aware thresholds based on trend direction
            # #
            # #
            # #
            # #
            # In a strong uptrend, RSI 50-70 = bullish momentum (not "neutral"),
            #   and pullbacks to 40-50 are oversold, not neutral.
            # In a strong downtrend, RSI 30-50 = bearish momentum (not "npeutral"),
            #   and bounces to 50-60 are overbought, not neutral.
            # In ranging, standard thresholds apply.
            if position in ("STRONG UPTREND", "UPTREND"):
                if rsi_val > 75:
                    indicator_check["TREND SCORE"] -= 2
                    indicator_check["RSI"] = "OVERBOUGHT"
                elif rsi_val > 55:
                    indicator_check["TREND SCORE"] -= 1
                    indicator_check["RSI"] = "BULLISH"
                elif rsi_val > 40:
                    indicator_check["RSI"] = "RANGING"
                elif rsi_val > 30:
                    indicator_check["TREND SCORE"] += 1
                    indicator_check["RSI"] = "OVERSOLD"  # pullback in uptrend
                else:
                    indicator_check["TREND SCORE"] += 2
                    indicator_check["RSI"] = "OVERSOLD"  # deep pullback in uptrend
            elif position in ("STRONG DOWNTREND", "DOWNTREND"):
                if rsi_val > 60:
                    indicator_check["TREND SCORE"] -= 2
                    indicator_check["RSI"] = "OVERBOUGHT"
                elif rsi_val > 45:
                    indicator_check["TREND SCORE"] -= 1
                    indicator_check["RSI"] = "BEARISH"
                elif rsi_val > 30:
                    indicator_check["RSI"] = "RANGING"
                elif rsi_val > 20:
                    indicator_check["TREND SCORE"] += 1
                    indicator_check["RSI"] = "OVERSOLD"  # bounce in downtrend
                else:
                    indicator_check["TREND SCORE"] += 2
                    indicator_check["RSI"] = "OVERSOLD"  # deep oversold in downtrend
            else:  # RANGING — standard thresholds
                if rsi_val > 70:
                    indicator_check["TREND SCORE"] -= 2
                    indicator_check["RSI"] = "OVERBOUGHT"
                elif rsi_val > 55:
                    indicator_check["TREND SCORE"] -= 1
                    indicator_check["RSI"] = "BULLISH"
                elif rsi_val > 45:
                    indicator_check["RSI"] = "RANGING"
                elif rsi_val > 30:
                    indicator_check["TREND SCORE"] += 1
                    indicator_check["RSI"] = "OVERSOLD"
                else:
                    indicator_check["TREND SCORE"] += 2
                    indicator_check["RSI"] = "OVERSOLD"

            # Check Bollinger Volatility
            # #
            # #
            # #
            # #
            # #

            # Touching Upper Bollinger Band
            if bb_sma_pos >= 95:
                indicator_check["BB Touching Upper"] = True
                indicator_check["VOLATILITY SCORE"] += 1

            # Approaching Upper Bollinger Band
            elif bb_sma_pos >= 80:
                indicator_check["BB Touching Upper"] = "APPROACHING"
                indicator_check["VOLATILITY SCORE"] += 0.5

            # Touching Lower Bollinger Band
            if bb_sma_pos <= 5:
                indicator_check["BB Touching Lower"] = True
                indicator_check["VOLATILITY SCORE"] += 1

            # Approaching Lower Bollinger Band
            elif bb_sma_pos <= 20:
                indicator_check["BB Touching Lower"] = "APPROACHING"
                indicator_check["VOLATILITY SCORE"] += 0.5

            # Outside Upper Bollinger Band
            if sma_val > bb_u or bb_sma_pos > 100:
                indicator_check["BB Outside Band"] = True
                indicator_check["VOLATILITY SCORE"] += 2

            # Outside Lower Bollinger Band
            if sma_val < bb_l or bb_sma_pos < 0:
                indicator_check["BB Outside Band"] = True
                indicator_check["VOLATILITY SCORE"] -= 2

            # Bandwidth deviation from average
            #print(f"BB BANDWIDTH AVG: {bb_bandwidth_avg}\n BB Bandwidth: {bb_bandwidth_val}\n")
            if bb_bandwidth_avg > 0:
                bw_deviation = (bb_bandwidth_val - bb_bandwidth_avg) / bb_bandwidth_avg * 100
            else:
                bw_deviation = 0
            #print(f"BW DEVIATION: {bw_deviation}\n")
            if bw_deviation < -50:  # bandwidth 50%+ below average
                indicator_check["BB Bandwidth"] = "Squeezing"
                indicator_check["BB Volatility"] = "LOW"
                indicator_check["VOLATILITY SCORE"] -= 1
            elif bw_deviation > 50:  # bandwidth 50%+ above average
                indicator_check["BB Bandwidth"] = "Surging"
                indicator_check["BB Volatility"] = "HIGH"
                indicator_check["VOLATILITY SCORE"] += 1
            elif bw_deviation < 0:
                indicator_check["BB Volatility"] = "LOW"
                indicator_check["VOLATILITY SCORE"] -= 1
            elif bw_deviation > 0:
                indicator_check["BB Volatility"] = "HIGH"
                indicator_check["VOLATILITY SCORE"] += 1



            # Check Volume
            # #
            # #
            # #
            # #
            # #
            if volume_val >= 1.2:
                indicator_check["VOLUME SCORE"] = 1
                indicator_check["VOLUME"] = "HIGH"
            if volume_val >= 0.8:
                indicator_check["VOLUME"] = "NEUTRAL"
            if volume_val < 0.8:
                indicator_check["VOLUME SCORE"] = -1
                indicator_check["VOLUME"] = "LOW"


            # Check Average True Range (percentage-based volatility)
            # #
            # #
            # #
            # #
            # #
            if atr_val is not None and atr_val > 0:
                # Calculate ATR deviation from a baseline (using BB bandwidth average as proxy for historical volatility regime)

                if atr_val > 3:  # absolute threshold fallback (e.g., 3% ATR of price)
                    indicator_check["ATR"] = "HIGH VOLATILITY"
                    indicator_check["VOLATILITY SCORE"] += 1
                elif atr_val < 0.7:  # absolute threshold fallback
                    indicator_check["ATR"] = "LOW VOLATILITY"
                    indicator_check["VOLATILITY SCORE"] -= 1
                else:
                    indicator_check["ATR"] = "NORMAL"

            # Check MACD
            # #
            # #
            # #
            # #
            # You'd pass in hist_vals as a slice of the histogram series
            #print('MACD PREVIOUS HIST: ',  macd_hist_val, macd_hist_prev_val, type(macd_hist_val), type(macd_hist_prev_val))
            hist_trend = "expanding" if macd_prev_val > macd_val else "shrinking"

            if hist_trend == "shrinking" and abs(macd_hist_val) < abs(macd_hist_prev_val):
                indicator_check["MACD"] = "CONVERGING"  # sustained shrinkage
            elif hist_trend == "expanding":
                indicator_check["MACD"] = "DIVERGING"
            else:
                indicator_check["MACD"] = "STABLE"

            # if macd crosses above signal line
            if macd_sig_val <= macd_val and macd_sig_prev_val >= macd_prev_val:
                # BULLISH
                indicator_check["VOLATILITY SCORE"] += 1
                #print(
                #    f"MACD HAS CROSSED ABOVE THE SIGNAL LINE\n"
                #    f"  MACD:      {macd_val:.6f} -> {macd_sig_val:.6f}"
                #)
            # if macd crosses below signal line
            if macd_sig_val >= macd_val and macd_sig_prev_val <= macd_prev_val:
                # BEARISH
                indicator_check["VOLATILITY SCORE"] -= 1
                #print(
                #    f"MACD HAS CROSSED BELOW THE SIGNAL LINE\n"
                #    f"  MACD:      {macd_val:.6f} -> {macd_sig_val:.6f}"
                #)
            # if MACD crosses above zero
            if macd_val > 0 and macd_prev_val < 0:
                # Bullish
                indicator_check["VOLATILITY SCORE"] += 1
            # if MACD crosses below zero
            if macd_val < 0 and macd_prev_val > 0:
                indicator_check["VOLATILITY SCORE"] -= 1
                # Bearish

            # Calculate Trade Score
            # #
            # #
            # #
            # #
            # #
            trend_score = indicator_check["TREND SCORE"]
            volatility_score = indicator_check["VOLATILITY SCORE"]
            volume_score = indicator_check["VOLUME SCORE"]
            indicator_check["TRADE SCORE"] = trend_score + (volatility_score * 0.5) + volume_score
            trade_score = indicator_check["TRADE SCORE"]

            if indicator_check["TRADE SCORE"] >= 3.0:
                isItABuy = "STRONG BUY"
            elif indicator_check["TRADE SCORE"] >= 1.5:
                isItABuy = "BUY"
            elif indicator_check["TRADE SCORE"] <= -3.0:
                isItABuy = "STRONG SELL"
            elif indicator_check["TRADE SCORE"] <= -0.5:
                isItABuy = "SELL"
            else:
                isItABuy = "HOLD"
            print("==============================")
            print(f'''Timestamp: {date}''')
            print(f'''Indicator Check: {indicator_check}''')
            print(f"TRADE SCORE: {trade_score}")
            print(f"TREND SCORE: {trend_score}")
            print(f"VOLUME SCORE: {volume_score}")
            print(f"VOLATILITY SCORE: {volatility_score}")
            print(f"What do?: {isItABuy}")
            # Strategies
            # #
            # #
            # #
            # Trend Pullback Buy
            #isItABuy = "NOTHING"
            #if (indicator_check["Trend Direction"] == "UPTREND" or indicator_check["Trend Direction"] == "STRONG UPTREND") and indicator_check["RSI"] == "OVERSOLD" and (
            #    indicator_check["BB Touching Lower"] is True or indicator_check["BB Touching Lower"] == "APPROACHING"):
            #            #if indicator_check["ATR"] == "NORMAL":
            #            isItABuy = "BUY"
            #if indicator_check["BB Touching Upper"] is True or indicator_check["RSI"] == "OVERBOUGHT": # or macd need to fix this
            #    isItABuy = "SELL"
#
#            # Squeeze Breakout
#            if indicator_check["BB Bandwidth"] == "Squeezing" or indicator_check["BB Outside Band"] is True:
#                    isItABuy = "BUY"



        #print(f"SMA: {sma_val:.4f} | EMA: {ema_val:.4f} | CMA: {cma_val:.4f} | 10 EMA: {ten_ema_val:.4f} | 20 EMA: {twenty_ema_val:.4f} | 50 EMA: {fifty_ema_val:.4f} | 200 EMA: {two_hundred_ema_val:.4f}")
        #print(f"BB:  U={bb_u:.4f} M={bb_m:.4f} L={bb_l:.4f}")
        #print(f"RSI: {rsi_val:.4f}")
        #print(f"MACD: {macd_val:.4f} | Signal: {macd_sig_val:.4f} | Hist: {macd_hist_val:.4f}")
        #print(f"ATR: {atr_val:.4f}")
        #print(f"VOLUME: {volume_val:.4f}")
        #print(f"Action to Take: {isItABuy}")
        #print(f"Active Trades: {config.txid}")
        if isItABuy == "STRONG BUY":
            config.ledger, config.balance, config.profit, config.buys_ran, config.sells_ran, trade_id = trade.backtest_trade(symbol,row.open,isItABuy,date,None)
            if trade_id is not None:
                config.txid.append(trade_id)
            #print(f"BUY LEDGER: {config.txid}")
        if isItABuy == "STRONG SELL" and len(config.txid) > 0:
            #print(f"SELL DETECTED FOR {config.txid[0]}")
            config.ledger, config.balance, config.profit, config.buys_ran, config.sells_ran, trade_id = trade.backtest_trade(symbol,row.open,isItABuy,date,config.txid[0])
    if len(config.ledger) > 0:
        trade.print_trade_summary(config.ledger,config.balance,config.profit,config.buys_ran,config.sells_ran)
    else:
        print("No trades initiated.")

def stock_backtest():
    #### SYMBOL ####
    dailyValues = {"time":[],}

    request_params = StockBarsRequest(
                            symbol_or_symbols=[config.stock_symbol],
                            timeframe=config.timeframe,
                            start=datetime(config.start_year, config.start_month, config.start_day),
                            end=datetime(config.end_year, config.end_month, config.end_day)
                     )


    bars = stock_client.get_stock_bars(request_params)
    # convert to dataframe
    backtest(request_params, bars, config.stock_symbol)



def crypto_backtest():
    #### SYMBOL ####
    dailyValues = {"time":[],}

    request_params = CryptoBarsRequest(
                            symbol_or_symbols=[config.crypto_symbol],
                            timeframe=config.timeframe,
                            start=datetime(config.start_year, config.start_month, config.start_day),
                            end=datetime(config.end_year, config.end_month, config.end_day)
                     )


    bars = crypto_client.get_crypto_bars(request_params)
    # convert to dataframe
    backtest(request_params,bars,config.crypto_symbol)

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


crypto_backtest()
#crypto_graph()
#stock_backtest()
#stock_graph()
