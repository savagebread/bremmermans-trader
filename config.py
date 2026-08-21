from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
from copy import deepcopy
import config as _config_module
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
import os
load_dotenv()


# Alpaca Trading Config
api_key = os.getenv("API_KEY")
secret_key = os.getenv("SECRET_KEY")

# Crypto Data API Key
crypto_data_api_key = os.getenv("CRYPTO_DATA_API_KEY")
crypto_data_api_key_2 = os.getenv("CRYPTO_DATA_API_KEY_2")
crypto_data_api_key_3 = os.getenv("CRYPTO_DATA_API_KEY_3")


# ── US equity market hours (NYSE / NASDAQ) ──────────────────────────
# Regular session: 9:30 AM – 4:00 PM ET, Mon-Fri
_ETS = ZoneInfo("America/New_York")
_UTC = ZoneInfo("UTC")
_MORNING = 9 * 60 + 30   # 570  (9:30 AM)
_CLOSING = 16 * 60       # 960  (4:00 PM)
_EOD_BAR_CLOSED = False   # tracks whether we already closed the final bar today


sell_triggers = ["SELL", "STRONG SELL"]
buy_triggers = ["BUY", "STRONG BUY"]

# Sample of Forward tests on 4 month runs
forward_test_sample_4m = {
    #"Start of 2022":[[2022,1,1],[2022,4,1]], # Start 2022
    #"Mid 2022":[[2022,4,1],[2022,8,1]], # Mid 2022
    #"End 2022":[[2022,8,1],[2023,1,1]], # End 2022
    "Start 2023":[[2023,1,1],[2023,4,1]], # Start 2023
    "Mid 2023":[[2023,4,1],[2023,8,1]], # Mid 2023
    "End 2023":[[2023,8,1],[2024,1,1]], # End 2023
    "Start 2024":[[2024,1,1],[2024,4,1]], # Start 2024
    "Mid 2024":[[2024,4,1],[2024,8,1]], # Mid 2024
    "End 2024":[[2024,8,1],[2025,1,1]], # End 2024
    "Start 2025":[[2025,1,1],[2025,4,1]], # Start 2025
    "Mid 2025":[[2025,4,1],[2025,8,1]], # Mid 2025
    "End 2025":[[2025,8,1],[2026,1,1]], # End 2025
    "Start 2026":[[2026,1,1],[2026,4,1]], # Start 2026
    "Mid 2026":[[2026,4,1],[2026,8,1]], # Mid 2026
    "End 2026":[[2026,8,1],[2027,1,1]], # End 2026


}

# Sample of Forward tests on 1 year runs
forward_test_sample_1y = {
    #"21-22":[[2021,1,1],[2022,1,1]], # 21-22
    "22-23":[[2022,1,1],[2023,1,1]], # 22-23
    "23-24":[[2023,1,1],[2024,1,1]], # 23-24
    "24-25":[[2024,1,1],[2025,1,1]], # 24-25
    #"25-26":[[2025,1,1],[2026,1,1]], # 25-26
    "26-*":[[2026,1,1],[2026,8,10]], # 26-Now
}

# Sample of Forward tests on 2 year runs
forward_test_sample_2y = {
    #"20-22":[[2020,1,1],[2022,1,1]], # 20-22
    "22-24":[[2022,1,1],[2024,1,1]], # 22-24
    "24-26":[[2024,1,1],[2026,1,1]], # 24-26
    "26-*":[[2026,1,1],[2026,8,12]], # 26-Now
}

# Sample of Forward tests on 6 month runs
forward_test_sample_6m = {
    #"H1 2022":[[2022,1,1],[2022,7,1]], # H1 2022
    #"H2 2022":[[2022,7,1],[2023,1,1]], # H2 2022
    "H1 2023":[[2023,1,1],[2023,7,1]], # H1 2023
    "H2 2023":[[2023,7,1],[2024,1,1]], # H2 2023
    "H1 2024":[[2024,1,1],[2024,7,1]], # H1 2024
    "H2 2024":[[2024,7,1],[2025,1,1]], # H2 2024
    "H1 2025":[[2025,1,1],[2025,7,1]], # H1 2025
    "H2 2025":[[2025,7,1],[2026,1,1]], # H2 2025
    "H1 2026":[[2026,1,1],[2026,7,1]], # H1 2026
}

# Sample of Forward tests on 3 month runs
forward_test_sample_3m = {
   # "Q1 2022":[[2022,1,1],[2022,4,1]], # Q1 2022
   # "Q2 2022":[[2022,4,1],[2022,7,1]], # Q2 2022
  #  "Q3 2022":[[2022,7,1],[2022,10,1]], # Q3 2022
   # "Q4 2022":[[2022,10,1],[2023,1,1]], # Q4 2022
    "Q1 2023":[[2023,1,1],[2023,4,1]], # Q1 2023
    "Q2 2023":[[2023,4,1],[2023,7,1]], # Q2 2023
    "Q3 2023":[[2023,7,1],[2023,10,1]], # Q3 2023
    "Q4 2023":[[2023,10,1],[2024,1,1]], # Q4 2023
    "Q1 2024":[[2024,1,1],[2024,4,1]], # Q1 2024
    "Q2 2024":[[2024,4,1],[2024,7,1]], # Q2 2024
    "Q3 2024":[[2024,7,1],[2024,10,1]], # Q3 2024
    "Q4 2024":[[2024,10,1],[2025,1,1]], # Q4 2024
    "Q1 2025":[[2025,1,1],[2025,4,1]], # Q1 2025
    "Q2 2025":[[2025,4,1],[2025,7,1]], # Q2 2025
    "Q3 2025":[[2025,7,1],[2025,10,1]], # Q3 2025
    "Q4 2025":[[2025,10,1],[2026,1,1]], # Q4 2025
    "Q1 2026":[[2026,1,1],[2026,4,1]], # Q1 2026
    "Q2 2026":[[2026,4,1],[2026,7,1]], # Q2 2026
}

# Sample of Forward tests on 1 month runs
forward_test_sample_1m = {
    "Jan 2026":[[2026,1,1],[2026,2,1]],
    "Feb 2026":[[2026,2,1],[2026,3,1]],
    "Mar 2026":[[2026,3,1],[2026,4,1]],
    "Apr 2026":[[2026,4,1],[2026,5,1]],
    "May 2026":[[2026,5,1],[2026,6,1]],
    "Jun 2026":[[2026,6,1],[2026,7,1]],
    "Jul 2026":[[2026,7,1],[2026,8,1]],
    "Aug 2026":[[2026,8,1],[2026,9,1]],
}

test_sample = forward_test_sample_1y



# Training Date Range
start_year, start_month, start_day = 2022, 1,1
end_year, end_month, end_day = 2022, 8, 7

# Trade Settings
profit_scale = 20000
risk_per_trade_pct = 0.20        # Risk 20% of balance per trade
shares_purchase_qty = 100
max_active_trades = 10
balance = 2000
slippage_pct = 0.003  # 0.3% slippage (1 tick for most stocks)
take_profit = 0.20 #8% for 1 minute, 2% for 15
stop_loss = 0.10 #8% for 1 minute, 1% for 15
stop_loss_mult = 2.0    # 2× ATR
take_profit_mult = 3.0  # 3× ATR
drawdown_risk = 1.0 # 1.0 is the whole account, 0.5 is 50%, 0.2 is 20% etc.

max_elites = 0.10 # percentage of elites to keep 0.1 is 10%
mutation_range = 6 # picks a number between 1 and this, mutates on 6 (why not)
# Risk-free rate for Sharpe/Sortino/Calmar ratios (annualized)
risk_free_rate = 0.0
paper_trade = True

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
timeframe_file_name = "1m"

MAX_THREADS=200
max_generations = 200
max_population = 200

champion = {
    "id": 1262374136972191978,
    "ret_1d_strong": 0.6,
    "ret_3d_strong": 2.82,
    "ret_3d_mild": 2.84,
    "ret_5d_mild": 0.38,
    "ema_deviation": 0.54,
    "rsi_ob_uptrend": 79,
    "rsi_bull_uptrend": 64,
    "rsi_osc_uptrend": 44,
    "rsi_os_uptrend": 25,
    "rsi_ob_downtrend": 59,
    "rsi_bear_downtrend": 50,
    "rsi_osc_downtrend": 24,
    "rsi_os_downtrend": 13,
    "rsi_ob_range": 63,
    "rsi_bull_range": 62,
    "rsi_osc_range": 37,
    "rsi_os_range": 39,
    "bb_touch_upper": 89,
    "bb_approach_upper": 72,
    "bb_touch_lower": 1,
    "bb_approach_lower": 24,
    "bb_bw_squeeze": -55,
    "bb_bw_surge": 45,
    "vol_high": 1.96,
    "vol_neutral": 0.57,
    "atr_high": 1.49,
    "atr_low": 0.86,
    "strong_buy": 3.81,
    "buy": 2.94,
    "strong_sell": -1.51,
    "sell": -1.56
}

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
        self.equity_curve = []
        self.drawdown = {}


    @property
    def capital_in_active(self):
        return sum(
            t.get("total cost", 0)
            for t in self.trade_ledger.values()
            if t.get("status") == "active trade"
        )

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
