import pandas as pd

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
