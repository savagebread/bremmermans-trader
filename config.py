from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
# Alpaca Trading Config

# API Credentials
api_key = "PKUCNIV3YVVVYBE6FBSNN6YYC3"
secret_key = "C8Emn9WGYACbJ5HeWN6sULgSsuDRtEGKFs3UXnyfUHBL"

# Symbols
stock_symbol = "F"
crypto_symbol = "BTC/USD"

# Date Range
start_year, start_month, start_day = 2025, 5, 22
end_year, end_month, end_day = 2025, 8, 25

# Trading State
ledger = []
balance = 1000000.0
profit = 0.0
buys_ran = 0
sells_ran = 0
txid = []

# Trade Settings
shares_purchase_qty = 1
max_active_trades = 10
trade_ledger = {}


# Timeframes
month = TimeFrame.Month
week = TimeFrame.Week
day = TimeFrame.Day
hour = TimeFrame.Hour
minute = TimeFrame.Minute
minute_15 = TimeFrameUnit(15, minute)
minute_30 = TimeFrameUnit(30, minute)
timeframe = hour

period_map = {
        '1 Day': {"sma": 5, "rsi": 14, "macd_fast": 12, "macd_slow": 26,
                  "macd_signal": 9, "atr": 14, "bb": 20, "volume": 20},
        '1 Hour': {"sma": 3, "rsi": 7, "macd_fast": 6, "macd_slow": 13,
                   "macd_signal": 4, "atr": 7, "bb": 10, "volume": 14},
       '1 Minute': {"sma": 1, "rsi": 3, "macd_fast": 3, "macd_slow": 6,
                      "macd_signal": 2, "atr": 4, "bb": 5, "volume": 7},
        '15 Minute': {"sma": 2, "rsi": 5, "macd_fast": 5, "macd_slow": 11,
                       "macd_signal": 3, "atr": 5, "bb": 7, "volume": 10},
        '30 Minute': {"sma": 2, "rsi": 6, "macd_fast": 5, "macd_slow": 12,
                       "macd_signal": 4, "atr": 6, "bb": 8, "volume": 11},
    }
period = ""
# 1 Hour
# 1 Day
# 1 Minute
# 15 Minute
# 30 Minute

if timeframe.unit_value == TimeFrame.Minute.unit_value:
    period = "1 Minute"
if timeframe.unit_value == TimeFrame.Hour.unit_value:
    period = "1 Hour"
if timeframe.unit_value == TimeFrame.Day.unit_value:
    period = "1 Day"
if timeframe.unit_value == minute_15:
    period = "15 Minute"
if timeframe.unit_value == minute_30:
    period = "30 Minute"
