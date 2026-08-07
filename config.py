from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
from copy import deepcopy
import config as _config_module

# Alpaca Trading Config
api_key = "PKUCNIV3YVVVYBE6FBSNN6YYC3"
secret_key = "C8Emn9WGYACbJ5HeWN6sULgSsuDRtEGKFs3UXnyfUHBL"

# Symbols
trade_for = "stocks"
stock_symbol = "XOM"
crypto_symbol = "ETH/USD"

sell_triggers = ["SELL", "STRONG SELL"]
buy_triggers = ["BUY", "STRONG BUY"]

# Date Range
start_year, start_month, start_day = 2022, 4,1
end_year, end_month, end_day = 2022, 8, 1

# Trade Settings
profit_scale = 1000
risk_per_trade_pct = 0.20        # Risk 20% of balance per trade
shares_purchase_qty = 100
max_active_trades = 10
balance = 2000
slippage_pct = 0.003  # 0.3% slippage (1 tick for most stocks)
take_profit = 0.02
stop_loss = 0.01


# Timeframes
month = TimeFrame.Month
week = TimeFrame.Week
day = TimeFrame.Day
hour = TimeFrame.Hour
minute = TimeFrame.Minute
minute_15 = TimeFrame(15, TimeFrameUnit.Minute)
minute_30 = TimeFrame(30, TimeFrameUnit.Minute)
timeframe = minute_15
period = '1 Minute'
timeframe_file_name = "15m"

MAX_THREADS=200
max_generations = 200
max_population = 200

champion = {}

def new_config():
    state = TradingState()
    state.reset()
    return state

class TradingState:
    """Mutable trading state that gets reset between population specimens."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.ledger = []
        self.balance = balance
        self.profit = 0.0
        self.buys_ran = 0
        self.sells_ran = 0
        self.txid = []
        self.trade_ledger = {}

    def sync_to_module(self, module):
        """Push state into a module's namespace (e.g., config, trade, main)."""
        for attr in ['ledger', 'balance', 'profit', 'buys_ran', 'sells_ran', 'txid', 'trade_ledger']:
            setattr(module, attr, getattr(self, attr))

    def sync_from_module(self, module):
        """Pull state from a module's namespace (e.g., trade, main back into config)."""
        for attr in ['ledger', 'balance', 'profit', 'buys_ran', 'sells_ran', 'txid', 'trade_ledger']:
            setattr(self, attr, getattr(module, attr))



if timeframe == month:
    period = "1 Month"
    timeframe_file_name = "1M"
elif timeframe == week:
    period = "1 Week"
    timeframe_file_name = "1w"
elif timeframe == day:
    period = "1 Day"
    timeframe_file_name = "1d"
elif timeframe == hour:
    period = "1 Hour"
    timeframe_file_name = "1h"
elif timeframe == minute_15:
    period = "15 Minutes"
    timeframe_file_name = "15m"
elif timeframe == minute_30:
   period = "30 Minutes"
   timeframe_file_name = "30m"
elif timeframe == minute:
   period = "1 Minute"
   timeframe_file_name = "1m"

period_map = {
    '1 Day': {
        "sma": 20, "ema_fast": 10, "ema_slow": 100, "ema_dev_smooth": 2,
        "rsi": 14,
        "macd_fast": 12, "macd_slow": 26, "macd_signal": 9,
        "atr": 14, "bb": 20, "volume": 20
    },
    '1 Hour': {
        "sma": 10, "ema_fast": 12, "ema_slow": 120, "ema_dev_smooth": 3,
        "rsi": 14,
        "macd_fast": 12, "macd_slow": 26, "macd_signal": 9,
        "atr": 14, "bb": 20, "volume": 20
    },
    '30 Minutes': {
        "sma": 15, "ema_fast": 15, "ema_slow": 150, "ema_dev_smooth": 3,
        "rsi": 14,
        "macd_fast": 12, "macd_slow": 26, "macd_signal": 9,
        "atr": 14, "bb": 20, "volume": 20
    },
    '15 Minutes': {
        "sma": 20, "ema_fast": 15, "ema_slow": 150, "ema_dev_smooth": 5,
        "rsi": 14,
        "macd_fast": 12, "macd_slow": 26, "macd_signal": 9,
        "atr": 14, "bb": 20, "volume": 20
    },
    '1 Minute': {
        "sma": 20, "ema_fast": 10, "ema_slow": 100, "ema_dev_smooth": 10,
        "rsi": 14,
        "macd_fast": 12, "macd_slow": 26, "macd_signal": 9,
        "atr": 14, "bb": 20, "volume": 20
    },
}


# Thresholds
ret_1d_strong = 2.0
ret_3d_strong = 2.5
ret_3d_mild = 1.0
ret_5d_mild = 1.0
ema_deviation = 3.0

rsi_ob_uptrend = 75
rsi_bull_uptrend = 55
rsi_osc_uptrend = 40
rsi_os_uptrend = 30
rsi_ob_downtrend = 60
rsi_bear_downtrend = 45
rsi_osc_downtrend = 30
rsi_os_downtrend = 20
rsi_ob_range = 70
rsi_bull_range = 55
rsi_osc_range = 45
rsi_os_range = 30

bb_touch_upper = 95
bb_approach_upper = 80
bb_touch_lower = 5
bb_approach_lower = 20
bb_bw_squeeze = -50
bb_bw_surge = 50

vol_high = 1.2
vol_neutral = 0.8

atr_high = 3.0
atr_low = 0.7

score_strong_buy = 3.0
score_buy = 1.5
score_strong_sell = -3.0
score_sell = -0.5

indicator_thresholds = {
    'ret_1d_strong': ret_1d_strong,
    'ret_3d_strong': ret_3d_strong,
    'ret_3d_mild': ret_3d_mild,
    'ret_5d_mild': ret_5d_mild,
    'ema_deviation': ema_deviation,
    'rsi_ob_uptrend': rsi_ob_uptrend,
    'rsi_bull_uptrend': rsi_bull_uptrend,
    'rsi_osc_uptrend': rsi_osc_uptrend,
    'rsi_os_uptrend': rsi_os_uptrend,
    'rsi_ob_downtrend': rsi_ob_downtrend,
    'rsi_bear_downtrend': rsi_bear_downtrend,
    'rsi_osc_downtrend': rsi_osc_downtrend,
    'rsi_os_downtrend': rsi_os_downtrend,
    'rsi_ob_range': rsi_ob_range,
    'rsi_bull_range': rsi_bull_range,
    'rsi_osc_range': rsi_osc_range,
    'rsi_os_range': rsi_os_range,
    'bb_touch_upper': bb_touch_upper,
    'bb_approach_upper': bb_approach_upper,
    'bb_touch_lower': bb_touch_lower,
    'bb_approach_lower': bb_approach_lower,
    'bb_bw_squeeze': bb_bw_squeeze,
    'bb_bw_surge': bb_bw_surge,
    'vol_high': vol_high,
    'vol_neutral': vol_neutral,
    'atr_high': atr_high,
    'atr_low': atr_low,
    'strong_buy': score_strong_buy,
    'buy': score_buy,
    'strong_sell': score_strong_sell,
    'sell': score_sell,
}
