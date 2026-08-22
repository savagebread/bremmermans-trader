import uuid
import config
import csv
import os
import re
import numpy as np
import threading
from alpaca.data.timeframe import TimeFrame
import genetic_testing
import calculations
import drawdown
from alpaca.data.live import CryptoDataStream
import config
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import GetOrdersRequest, MarketOrderRequest, TakeProfitRequest, StopLossRequest
from datetime import datetime, timedelta
import pandas as pd
import trade
from alpaca.trading.enums import OrderSide, QueryOrderStatus, TimeInForce, OrderClass
from alpaca.data import CryptoHistoricalDataClient, StockBarsRequest, CryptoBarsRequest, StockHistoricalDataClient, OptionHistoricalDataClient

crypto_client = CryptoHistoricalDataClient()
stock_client = StockHistoricalDataClient(config.api_key, config.secret_key)
option_client = OptionHistoricalDataClient(config.api_key, config.secret_key)

def get_active_trades(ledger):
    active_trades = {}
    active_trade_count = 0
    for key, trades in ledger.items():
        if trades["status"] == "active trade":
            active_trades[key] = trades.copy()
            active_trade_count += 1
    return active_trades, active_trade_count

def backtest_trade(symbol, current_price, action, sell_trigger, timestamp, trade_id, state, atr_val):
    active_trades, active_trade_total = get_active_trades(state.trade_ledger)
    max_shares = int(state.balance / current_price)
    target_position_value = state.balance * config.risk_per_trade_pct
    shares = min(max_shares, (target_position_value / current_price))
    effective_buy_price = current_price * (1 + config.slippage_pct)
    total_cost = effective_buy_price * shares
    stop_loss = current_price - (atr_val * config.stop_loss_mult)
    take_profit = current_price + (atr_val * config.take_profit_mult)
    #print(f"Shares u could buy: {shares}")

    # if we don't exceed max active trades, we have a buy trigger in our actino call, and we don't exceed drawdown risk on our balance
    #print(state.balance, config.drawdown_risk, state.drawdown)
    # and state.drawdown <= (state.balance * config.drawdown_risk)
    if config.max_active_trades > active_trade_total and action in config.buy_triggers :
        trade_id = str(uuid.uuid4())
        #purchase_price = effective_buy_price * config.shares_purchase_qty
        if total_cost > state.balance:
            # Buy what we can afford
            shares = float((state.balance) / effective_buy_price)
            #print(shares)
            total_cost = effective_buy_price * shares
            #print(f"Buying what we can afford: {total_cost}, {shares}, {current_price}")
            if shares == 0:
                return state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, trade_id
        #else:
            #shares = config.shares_purchase_qty  # or dynamic calculation

        if shares != 0:
            state.trade_ledger[trade_id] = {
                "symbol": symbol,
                "price": float(current_price),
                "action": "BUY",
                "buy_timestamp": timestamp,
                "status": "active trade",
                "share qty": shares,
                "period_name": getattr(state, "period_name", "Unknown Period"),
                "purchase price": effective_buy_price,
                "total cost": total_cost,
                "stop_loss": stop_loss,
                "take_profit": take_profit,
                "balance after trade": state.balance - total_cost
            }
            state.balance -= total_cost
            state.buys_ran += 1
        return state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, trade_id

    if action in config.sell_triggers and len(active_trades) > 0:
        symbol_trade = None
        for tid, t in active_trades.items():
            if t["symbol"] == symbol:
                symbol_trade = (tid, t)
                break

        if symbol_trade:
            trade_id = symbol_trade[0]
        elif trade_id in active_trades:
            pass  # keep existing trade_id
        else:
            trade_id = next(iter(active_trades))  # fallback: any trade

        if trade_id not in dict(active_trades):
            trade_id = next(iter(active_trades))
        purchase_price = state.trade_ledger[trade_id]["purchase price"]
        share_qty = state.trade_ledger[trade_id]["share qty"]
        effective_sell_price = current_price * (1 - config.slippage_pct)
        proceeds = effective_sell_price * share_qty
        trade_profit = ((effective_sell_price * share_qty) - (purchase_price * share_qty))
        state.trade_ledger[trade_id]["status"] = "SOLD"
        state.trade_ledger[trade_id]["action"] = "SELL"
        state.trade_ledger[trade_id]["sell_timestamp"] = timestamp
        state.trade_ledger[trade_id]["profit"] = float(trade_profit)
        state.trade_ledger[trade_id]["sell_trigger"] = sell_trigger
        state.trade_ledger[trade_id]["sell_price"] = effective_sell_price

        state.trade_ledger[trade_id].update({
            "slippage_pct": config.slippage_pct,
            "effective_buy_price": effective_buy_price,
            "effective_sell_price": effective_sell_price,
            "balance after trade": state.balance + proceeds
        })

        state.balance += proceeds
        state.profit += trade_profit

        #trade_profit = proceeds - (purchase_price * share_qty)
        #print(config.timeframe,config.timeframe_file_name,config.period)
        #print(f"Sell performed, {trade_id}, {state.trade_ledger[trade_id]["buy_timestamp"]}: {purchase_price}, {timestamp}: {effective_sell_price}")
        state.sells_ran += 1

    return state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, trade_id

def get_active_orders(client,symbol):
    #params = GetOrdersRequest(status=QueryOrderStatus.ALL)
    symbol = symbol.replace("/", "")
    open_orders = client.get_all_positions()
    #open_orders = [o for o in open_orders if o.status != 'cancelled' and o.symbol == symbol]
    #print(f"OPEN ORDERS: {open_orders}")
    #print(len(open_orders))
    return(len(open_orders))

def get_alpaca_account(trading_client):
    return trading_client.get_account()

def get_sell_qty(symbol): # shitty implementation of first in first out, so we get the first in the list by symbol
    paper = True
    symbol = symbol.replace('/','')
    trading_client = TradingClient(config.api_key, config.secret_key, paper=paper)
    positions = trading_client.get_all_positions()
    #print(positions)
    #print(symbol)
    #print(positions[1])
    for position in positions:
        #print(f"Symbol: {position.symbol}")
        #print(symbol, position.symbol)
        if position.symbol == symbol:
            sell_shares = position.qty
            #print("Sell shares: {sell_shares}")
            return sell_shares 
    return None

def get_alpaca_balance():
    print()

def alpaca_trade(symbol, trade_action, price, atr_val, trade_for):
    paper=config.paper_trade #enables paper trading
    trading_client = TradingClient(config.api_key, config.secret_key, paper=paper)
    account_info = get_alpaca_account(trading_client)
    max_shares = float(float(account_info.non_marginable_buying_power) / price)
    target_position_value = config.balance * config.risk_per_trade_pct
    buy_shares_qty = min(max_shares, (target_position_value / price))
    effective_buy_price = price * (1 + config.slippage_pct)
    total_cost = effective_buy_price * buy_shares_qty

    sell_qty = get_sell_qty(symbol)
    stop_loss = price - (atr_val * config.stop_loss_mult) - 0.01
    take_profit = price + (atr_val * config.take_profit_mult) + 0.01
    #print(f"Shares u could buy: {shares}")

    print(stop_loss,take_profit,price,atr_val,config.stop_loss_mult,config.take_profit_mult)

    active_trade_total = get_active_orders(trading_client,symbol)
    if config.max_active_trades > active_trade_total:
        #purchase_price = effective_buy_price * config.shares_purchase_qty
        if total_cost > float(account_info.cash):
            # Buy what we can afford
            buy_shares_qty = (account_info.cash / effective_buy_price)
    side = ""
    print(f"TRADE ACTION: {trade_action}")
    if trade_action == "SELL":
        side = OrderSide.SELL
    elif trade_action == "BUY":
        side = OrderSide.BUY

    print(f"got a potential market order {side} - {sell_qty} - {buy_shares_qty}")




    if side is OrderSide.BUY and (float(account_info.cash) * config.drawdown_risk) > float(account_info.long_market_value): # if we don't exceed drawdown value during buys
        # Market order
        #preparing orders

        market_order_data = MarketOrderRequest(
            symbol=symbol,
            qty=buy_shares_qty,
            side=side,
            #limit_price = price,
            time_in_force=TimeInForce.GTC, # fill immediately or cancel
            )
        
        if trade_for == "stocks":
            market_order_data.order_class = OrderClass.BRACKET
            market_order_data.take_profit=TakeProfitRequest(limit_price=take_profit),
            market_order_data.stop_loss=StopLossRequest(stop_price=stop_loss)
        
        
        market_order = trading_client.submit_order(
                        order_data=market_order_data
                    )
        print("Market order made")
        print(market_order)
    elif side is OrderSide.SELL and sell_qty is not None:
        print("This is a sell order")
        market_order_data = MarketOrderRequest(
            symbol=symbol,
            qty=sell_qty,
            side=side,
            limit_price = price,
            time_in_force=TimeInForce.GTC # fill immediately or cancel
            )
        try:
            market_order = trading_client.submit_order(
                            order_data=market_order_data
                        )
            print(market_order)
        except Exception as e:
            print(e)

def c(text, color, bg=None):
    """Wrap text in ANSI color codes."""
    codes = {"black": 30, "red": 31, "green": 32, "yellow": 33,
             "blue": 34, "magenta": 35, "cyan": 36, "white": 37,
             "bright_black": 90, "bright_red": 91, "bright_green": 92,
             "bright_yellow": 93, "bright_blue": 94, "bright_magenta": 95,
             "bright_cyan": 96, "bright_white": 97}
    c_code = codes.get(color.lower(), 37)
    bg_code = ""
    if bg and bg.lower() in {"black": 40, "red": 41, "green": 42, "yellow": 43,
                              "blue": 44, "magenta": 45, "cyan": 46, "white": 47,
                              "bright_black": 100, "bright_red": 101, "bright_green": 102,
                              "bright_yellow": 103, "bright_blue": 104, "bright_magenta": 105,
                              "bright_cyan": 106, "bright_white": 107}:
        bg_code = str({"black": 40, "red": 41, "green": 42, "yellow": 43,
                        "blue": 44, "magenta": 45, "cyan": 46, "white": 47,
                        "bright_black": 100, "bright_red": 101, "bright_green": 102,
                        "bright_yellow": 103, "bright_blue": 104, "bright_magenta": 105,
                        "bright_cyan": 106, "bright_white": 107}[bg.lower()]) + ";"
    return f"\033[{bg_code}{c_code};1m{text}\033[0m"

def flatten_thresholds(d, prefix=""):
    """Recursively flatten nested dict into flat (key, value) pairs.

    Takes the nested indicator_thresholds from config.py (e.g. {'rsi': {'uptrend': {'ob': 75}}})
    and produces flat keys like 'rsi_uptrend_ob' with their corresponding values.
    This avoids storing dicts as string representations in the CSV.
    """
    items = []
    for k, v in d.items():
        key = f"{prefix}_{k}" if prefix else k
        if isinstance(v, dict):
            items.extend(flatten_thresholds(v, key))
        else:
            items.append((key, v))
    return items
# Thread Lock for Speciment recording
_specimen_lock = threading.Lock()

def sort_csv_by_fitness(file="genetic_results.csv"):
    """Sort the specimen CSV by fitness_score (descending) and overwrite the file."""
    if not os.path.isfile(file):
        print(f"File not found: {file}")
        return

    with open(file, 'r', newline='') as csvfile:
        reader = csv.reader(csvfile)
        header = next(reader)
        rows = list(reader)

    # Sort by fitness_score descending (highest fitness first)
    # fitness_score is at index 11 in the header
    score_idx = header.index('fitness_score')
    rows.sort(key=lambda r: float(r[score_idx]) if r[score_idx] else 0.0, reverse=True)

    with open(file, 'w', newline='') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(header)
        writer.writerows(rows)

def record_specimen_run(wins, losses, active, win_count, loss_count, win_rate, total_win_amount, total_loss_amount, thresholds, state, file):

    # Flatten nested config.indicator_thresholds into flat key-value pairs
    symbol = state.trade_ledger[next(iter(state.trade_ledger))]["symbol"]
    flat = flatten_thresholds(thresholds)

    # Base trading stats columns
    header = ['id','symbol', 'profit', 'total_trades',
            'buys_ran', 'sells_ran', 'wins',
            'losses', 'win_rate', 'active_trades' ,'total_win_amount', 'total_loss_amount', 'fitness_score',
            'max_dd_usd', 'max_dd_pct', 'calmar_ratio', 'sortino_ratio', 'sharpe_ratio',
            'max_dd_usd_portfolio', 'max_dd_pct_portfolio', 'calmar_ratio_portfolio', 'sortino_ratio_portfolio', 'sharpe_ratio_portfolio']

    # Append all indicator threshold keys as additional CSV columns
    header.extend([k for k, v in flat])

    total_trades = state.buys_ran + state.sells_ran

    fitness_score = genetic_testing.compute_fitness(win_count,loss_count,total_win_amount,total_loss_amount, total_trades,state.profit,win_rate)
    # Base trading stats values
    cash_dd = state.drawdown.get("cash", {}) if state.drawdown else {}
    portfolio_dd = state.drawdown.get("portfolio", {}) if state.drawdown else {}
    data = (thresholds['id'], symbol, state.profit, total_trades, state.buys_ran, state.sells_ran, win_count, loss_count, win_rate, len(active), total_win_amount, total_loss_amount, fitness_score,
            # Cash metrics
            cash_dd.get('max_dd_usd', 0), cash_dd.get('max_dd_pct', 0), cash_dd.get('calmar_ratio', 0), cash_dd.get('sortino_ratio', 0), cash_dd.get('sharpe_ratio', 0),
            # Portfolio metrics
            portfolio_dd.get('max_dd_usd', 0), portfolio_dd.get('max_dd_pct', 0), portfolio_dd.get('calmar_ratio', 0), portfolio_dd.get('sortino_ratio', 0), portfolio_dd.get('sharpe_ratio', 0))

    # Append all indicator threshold values to match the header columns
    data += tuple(v for k, v in flat)
    with _specimen_lock:
        file_exists = os.path.isfile(file)

        with open(file, 'a', newline='') as csvfile:
            writer = csv.writer(csvfile)
            if not file_exists:
                writer.writerow(header)
            writer.writerow(data)

def record_trial_run(wins, losses, active, win_count, loss_count, win_rate, total_win_amount, total_loss_amount, indicator_thresholds, state):
    # Flatten nested config.indicator_thresholds into flat key-value pairs
    flat = flatten_thresholds(indicator_thresholds)

    # Base trading stats columns
    header = ['symbol', 'profit', 'total_trades',
            'buys_ran', 'sells_ran', 'wins',
            'losses', 'win_rate', 'active_trades', 'total_win_amount', 'total_loss_amount']

    # Append all indicator threshold keys as additional CSV columns
    header.extend([k for k, v in flat])

    total_trades = state.buys_ran + state.sells_ran

    # Base trading stats values
    data = (state.trade_ledger[next(iter(state.trade_ledger))]["symbol"], state.profit, total_trades, state.buys_ran, state.sells_ran, win_count, loss_count, win_rate, len(active), total_win_amount, total_loss_amount)

    # Append all indicator threshold values to match the header columns
    data += tuple(v for k, v in flat)
    file_exists = os.path.isfile('trials.csv')
    with open('trials.csv', 'a', newline='') as csvfile:
        writer = csv.writer(csvfile)
        if not file_exists:
            writer.writerow(header)
        writer.writerow(data)



def get_trade_data(trade_ledger, balance, profit, buys_ran, sells_ran):
    wins = []
    losses = []
    active = []
    for tid, t in trade_ledger.items():
        if t["status"] == "SOLD" and t.get("profit") is not None:
            (wins if t["profit"] >= 0 else losses).append((tid, t))
        elif t["status"] == "active trade":
            active.append((tid, t))

    win_count = len(wins)
    loss_count = len(losses)
    win_rate = (win_count / (win_count + loss_count) * 100) if (win_count + loss_count) > 0 else 0.0
    total_win_amount = sum(w[1]["profit"] for w in wins)
    total_loss_amount = sum(l[1]["profit"] for l in losses)

    return wins, losses, active, win_count, loss_count, win_rate, total_win_amount, total_loss_amount

def print_trade_summary(wins, losses, active, win_count, loss_count, win_rate, total_win_amount, total_loss_amount, state, evaluation_type, thresholds=None, dd_metrics=None):
    """Pretty-print trade summary at the end of a backtest."""
    sep = c("=" * 64, "bright_cyan")
    thin_sep = c("-" * 64, "cyan")
    box_sep = c("╔" + c("═" * 62, "bright_cyan"), "bright_cyan") + c("╗\n", "bright_cyan")
    box_bot = c("╚" + c("═" * 62, "bright_cyan"), "bright_cyan" + "_" + c("╝", "bright_cyan"))
    mid_sep = c("╠" + c("═" * 62, "bright_cyan"), "bright_cyan") + c("╣\n", "bright_cyan")
    profit_color = "bright_green" if state.profit >= 0 else "bright_red"
    gain_color = "bright_green"
    loss_color_val = "bright_red"
    if evaluation_type == "forward-test":
        # Gotta make a print for this specific test. Should include everything below, but in a very brief and summarized version, without ledger, etc. High level view.
        #print(f"\n{box_sep}")
        #print(c("  ┃" + " " * 60 + "┃", "bright_cyan"))
        #print(c("  ┃" + f"  Total Trades: {state.buys_ran + state.sells_ran}  |  P/L: {state.profit:>+12,.4f}  ┃".ljust(62), profit_color))
        #print(c("  ┃" + f"  Buys: {state.buys_ran}  |  Sells: {state.sells_ran}  |  Active: {len(active)}  |  Win Rate: {win_rate:.1f}%  ┃".ljust(62), "bright_white"))
        #print(c("  ┃" + f"  Start Balance: {(state.balance - state.profit):>14,.4f}  |  Curr Balance: {state.balance:>14,.4f}  ┃".ljust(62), "bright_cyan"))
        #print(c("  ┃" + f"  Total P/L: {state.profit:>+14,.4f}  ┃".ljust(62), profit_color))
        #if total_win_amount or total_loss_amount:
        #    print(c("  ┃" + f"  Gains: {total_win_amount:>+14,.4f}  |  Losses: {total_loss_amount:>+14,.4f}  ┃".ljust(62), #"bright_white"))
        #print(f"{box_bot}\n")

        # Append forward-test summary to results file
        import json
        import math
        file_id_name = thresholds.get('id', 'N/A')
        results_file = f"results/{file_id_name}-forward_test_results.txt"
        period_name = getattr(state, 'period_name', 'Unknown Period')

        def _safe_json_val(v):
            """Replace inf/-inf/NaN with None for JSON compatibility."""
            if isinstance(v, float) and (math.isinf(v) or math.isnan(v)):
                return None
            return v

        start_bal = state.balance - state.profit

        # Load existing period records and all_trades from file
        period_records = []
        all_trades = {}
        has_header = False
        migrated_stats = None
        try:
            if os.path.isfile(results_file):
                with open(results_file, 'r') as rf:
                    content = rf.read()
                if 'Initial Indicators:' in content:
                    has_header = True
                # Try to parse JSON array at the very top of the file
                first_bracket = content.find('[')
                if first_bracket != -1:
                    last_bracket = content.rfind(']')
                    if last_bracket > first_bracket:
                        try:
                            period_records = json.loads(content[first_bracket:last_bracket + 1])
                            if not isinstance(period_records, list):
                                period_records = []
                        except (json.JSONDecodeError, ValueError):
                            period_records = []
                    # Try to parse all_trades dict after the array
                    after_array = content[last_bracket + 1:].lstrip()
                    first_brace = after_array.find('{')
                    if first_brace != -1:
                        last_brace = after_array.rfind('}')
                        if last_brace > first_brace:
                            try:
                                all_trades = json.loads(after_array[first_brace:last_brace + 1])
                                if not isinstance(all_trades, dict):
                                    all_trades = {}
                            except (json.JSONDecodeError, ValueError):
                                all_trades = {}
                else:
                    # Old format: single JSON object (not array) — extract stats for migration
                    first_brace = content.find('{')
                    if first_brace != -1:
                        last_brace = content.rfind('}')
                        if last_brace > first_brace:
                            try:
                                old_stats = json.loads(content[first_brace:last_brace + 1])
                                if isinstance(old_stats, dict) and 'total_periods' in old_stats:
                                    migrated_stats = old_stats
                            except (json.JSONDecodeError, ValueError):
                                pass
        except (IOError, OSError):
            pass

        # Migrate old format stats into a synthetic record if needed
        if migrated_stats and not period_records:
            period_records.append({
                'period_name': 'Migrated (27 periods)',
                'trades': migrated_stats.get('total_trades', 0),
                'buys': 0,
                'sells': 0,
                'win_count': 0,
                'loss_count': 0,
                'win_rate': 0.0,
                'profit': migrated_stats.get('cum_profit', 0.0),
                'balance': start_bal + migrated_stats.get('cum_profit', 0.0),
                'start_balance': start_bal,
                'win_amount': 0.0,
                'loss_amount': 0.0,
                'active_trades': 0
            })

        # Check if this period already exists (dedup/update)
        existing_idx = None
        for i, rec in enumerate(period_records):
            if rec.get('period_name') == period_name:
                existing_idx = i
                break

        # Compute per-period stats from trade_ledger
        period_wins = []
        period_losses = []
        for tid, t in state.trade_ledger.items():
            if t["status"] == "SOLD" and t.get("profit") is not None:
                (period_wins if t["profit"] >= 0 else period_losses).append((tid, t))

        period_win_count = len(period_wins)
        period_loss_count = len(period_losses)
        period_total_trades = period_win_count + period_loss_count
        period_win_rate = (period_win_count / period_total_trades * 100) if period_total_trades > 0 else 0.0
        period_win_amount = sum(w[1]["profit"] for w in period_wins)
        period_loss_amount = sum(l[1]["profit"] for l in period_losses)

        # Build or update this period's record
        cash_dd = state.drawdown.get("cash", {}) if state.drawdown else {}
        portfolio_dd = state.drawdown.get("portfolio", {}) if state.drawdown else {}
        period_record = {
            'period_name': period_name,
            'trades': period_total_trades,
            'buys': state.buys_ran,
            'sells': state.sells_ran,
            'win_count': period_win_count,
            'loss_count': period_loss_count,
            'win_rate': round(period_win_rate, 1),
            'profit': round(state.profit, 2),
            'balance': round(state.balance, 2),
            'start_balance': round(start_bal, 2),
            'win_amount': round(period_win_amount, 2),
            'loss_amount': round(period_loss_amount, 2),
            'active_trades': len(state.trade_ledger),
            # Cash metrics
            'max_dd_usd': cash_dd.get('max_dd_usd', 0.0),
            'max_dd_pct': cash_dd.get('max_dd_pct', 0.0),
            'calmar_ratio': cash_dd.get('calmar_ratio', 0.0),
            'sortino_ratio': cash_dd.get('sortino_ratio', 0.0),
            'sharpe_ratio': cash_dd.get('sharpe_ratio', 0.0),
            'var_95': cash_dd.get('var_95', 0.0),
            'var_99': cash_dd.get('var_99', 0.0),
            'ulcer_index': cash_dd.get('ulcer_index', 0.0),
            'start_balance_dd': cash_dd.get('start_balance', start_bal),
            'end_balance_dd': cash_dd.get('end_balance', state.balance),
            # Portfolio metrics
            'max_dd_usd_portfolio': portfolio_dd.get('max_dd_usd', 0.0),
            'max_dd_pct_portfolio': portfolio_dd.get('max_dd_pct', 0.0),
            'calmar_ratio_portfolio': portfolio_dd.get('calmar_ratio', 0.0),
            'sortino_ratio_portfolio': portfolio_dd.get('sortino_ratio', 0.0),
            'sharpe_ratio_portfolio': portfolio_dd.get('sharpe_ratio', 0.0),
            'var_95_portfolio': portfolio_dd.get('var_95', 0.0),
            'var_99_portfolio': portfolio_dd.get('var_99', 0.0),
            'ulcer_index_portfolio': portfolio_dd.get('ulcer_index', 0.0),
            'start_balance_dd_portfolio': portfolio_dd.get('start_balance', start_bal),
            'end_balance_dd_portfolio': portfolio_dd.get('end_balance', state.balance),
        }

        if existing_idx is not None:
            period_records[existing_idx] = period_record
        else:
            period_records.append(period_record)

        # Compute cumulative aggregates across all periods
        total_periods = len(period_records)
        total_trades = sum(r['trades'] for r in period_records)
        cum_profit = sum(r['profit'] for r in period_records)
        cum_win_amount = sum(r['win_amount'] for r in period_records)
        cum_loss_amount = sum(r['loss_amount'] for r in period_records)
        final_balance = period_records[-1]['balance'] if period_records else start_bal

        # Find best/worst by profit
        best_rec = max(period_records, key=lambda r: r['profit']) if period_records else None
        worst_rec = min(period_records, key=lambda r: r['profit']) if period_records else None

        # Find best/worst by win rate
        best_wr_rec = max(period_records, key=lambda r: r['win_rate']) if period_records else None
        worst_wr_rec = min(period_records, key=lambda r: r['win_rate']) if period_records else None

        # Find most/least active
        most_active_rec = max(period_records, key=lambda r: r['trades']) if period_records else None
        least_active_rec = min(period_records, key=lambda r: r['trades']) if period_records else None

        # Average P/L per period
        avg_profit_per_period = cum_profit / total_periods if total_periods > 0 else 0.0

        # Total gain/loss
        total_gain = max(0, cum_profit) if cum_win_amount > 0 else cum_win_amount
        total_loss = min(0, cum_profit) if cum_loss_amount < 0 else cum_loss_amount

        # Merge current period trades into all_trades
        for tid, t in state.trade_ledger.items():
            trade_copy = {**t, "_period": t.get("period_name", period_name)}
            for k in ("buy_timestamp", "sell_timestamp"):
                if k in trade_copy and not isinstance(trade_copy[k], str):
                    trade_copy[k] = str(trade_copy[k])
            all_trades[tid] = trade_copy
        # Build JSON: array + all_trades dict
        json_array = json.dumps(period_records, indent=2)
        json_all_trades = json.dumps(all_trades, indent=2)
        json_section = json_array + '\n\n' + json_all_trades + '\n'

        # ── Build human-readable output ──
        lines = []

        # Initial Indicators (first run only)
        if has_header:
            # Extract header from existing file
            try:
                with open(results_file, 'r') as rf:
                    existing = rf.read()
                ib_start = existing.find('Initial Indicators:')
                if ib_start != -1:
                    # Find where the JSON array/object starts (end of indicators section)
                    json_start = existing.find('{', ib_start)
                    bracket_start = existing.find('[', ib_start)
                    if json_start != -1 and (bracket_start == -1 or json_start < bracket_start):
                        # New format: indicators end before JSON array
                        lines.append(existing[ib_start:json_start])
                    elif bracket_start != -1:
                        lines.append(existing[ib_start:bracket_start])
                    else:
                        # Old format: extract only the indicator lines (up to "Backtest Results")
                        bt_start = existing.find('Backtest Results', ib_start)
                        if bt_start != -1:
                            lines.append(existing[ib_start:bt_start])
                        else:
                            lines.append(existing[ib_start:ib_start + 500])
            except (IOError, OSError):
                pass
        else:
            lines.append("Initial Indicators:\n")
            if thresholds:
                lines.append(f"  id: {thresholds.get('id', 'N/A')}\n")
                lines.append(f"  ret_1d_strong: {thresholds.get('ret_1d_strong', 'N/A')} | ret_3d_strong: {thresholds.get('ret_3d_strong', 'N/A')} | ret_3d_mild: {thresholds.get('ret_3d_mild', 'N/A')} | ret_5d_mild: {thresholds.get('ret_5d_mild', 'N/A')}\n")
                lines.append(f"  ema_deviation: {thresholds.get('ema_deviation', 'N/A')}\n")
                rsi_t = thresholds
                lines.append(f"  RSI: ob={rsi_t.get('rsi_ob_uptrend', 'N/A')} bull={rsi_t.get('rsi_bull_uptrend', 'N/A')} osc={rsi_t.get('rsi_osc_uptrend', 'N/A')} os={rsi_t.get('rsi_os_uptrend', 'N/A')} (uptrend) | ob={rsi_t.get('rsi_ob_downtrend', 'N/A')} bear={rsi_t.get('rsi_bear_downtrend', 'N/A')} osc={rsi_t.get('rsi_osc_downtrend', 'N/A')} os={rsi_t.get('rsi_os_downtrend', 'N/A')} (downtrend) | ob={rsi_t.get('rsi_ob_range', 'N/A')} bull={rsi_t.get('rsi_bull_range', 'N/A')} osc={rsi_t.get('rsi_osc_range', 'N/A')} os={rsi_t.get('rsi_os_range', 'N/A')} (range)\n")
                bb_t = thresholds
                lines.append(f"  Bollinger Bands: touch_upper={bb_t.get('bb_touch_upper', 'N/A')} approach_upper={bb_t.get('bb_approach_upper', 'N/A')} touch_lower={bb_t.get('bb_touch_lower', 'N/A')} approach_lower={bb_t.get('bb_approach_lower', 'N/A')} bw_squeeze={bb_t.get('bb_bw_squeeze', 'N/A')} bw_surge={bb_t.get('bb_bw_surge', 'N/A')}\n")
                lines.append(f"  Volume: high={thresholds.get('vol_high', 'N/A')} neutral={thresholds.get('vol_neutral', 'N/A')}\n")
                lines.append(f"  ATR: high={thresholds.get('atr_high', 'N/A')} low={thresholds.get('atr_low', 'N/A')}\n")
                lines.append(f"  Signals: strong_buy={thresholds.get('strong_buy', 'N/A')} buy={thresholds.get('buy', 'N/A')} strong_sell={thresholds.get('strong_sell', 'N/A')} sell={thresholds.get('sell', 'N/A')}\n")

        # Backtest Results header
        lines.append(f"\nBacktest Results (Start Balance: {start_bal:,.0f})\n")

        # Table header
        lines.append(f"{'Period':<22}| {'Trades':>6} | {'Win Rate':>8} | {'P/L':>12} | {'Cash DD($)':>10} | {'Cash DD(%)':>10} | {'Port DD($)':>10} | {'Port DD(%)':>10} | {'Calmar':>8}")
        lines.append(f"{'-'*22}|{'-'*6}|{'-'*8}|{'-'*12}|{'-'*10}|{'-'*10}|{'-'*10}|{'-'*10}|{'-'*8}")

        # Table rows
        for rec in period_records:
            cash_dd_usd = rec.get('max_dd_usd', 0)
            cash_dd_pct = rec.get('max_dd_pct', 0)
            port_dd_usd = rec.get('max_dd_usd_portfolio', cash_dd_usd)
            port_dd_pct = rec.get('max_dd_pct_portfolio', cash_dd_pct)
            calmar = rec.get('calmar_ratio', 0)
            lines.append(f"{rec['period_name']:<22}| {rec['trades']:>6} | {rec['win_rate']:>6.1f}% | {rec['profit']:>+12,.2f} | {cash_dd_usd:>+10,.2f} | {cash_dd_pct:>+9.2f}% | {port_dd_usd:>+10,.2f} | {port_dd_pct:>+9.2f}% | {calmar:>8.4f}")

        # Per-Period Review
        lines.append("\nPer-Period Review:")
        if best_rec:
            lines.append(f"  Best P/L:       {best_rec['period_name']} (+{best_rec['profit']:,.2f}, {best_rec['win_rate']:.1f}% WR)")
        if worst_rec:
            lines.append(f"  Lowest P/L:     {worst_rec['period_name']} ({worst_rec['profit']:,.2f}, {worst_rec['win_rate']:.1f}% WR)")
        if best_wr_rec:
            lines.append(f"  Best Win Rate:  {best_wr_rec['period_name']} ({best_wr_rec['win_rate']:.1f}%)")
        if worst_wr_rec:
            lines.append(f"  Worst Win Rate: {worst_wr_rec['period_name']} ({worst_wr_rec['win_rate']:.1f}%)")
        if most_active_rec:
            lines.append(f"  Most Active:    {most_active_rec['period_name']} ({most_active_rec['trades']} trades)")
        if least_active_rec:
            lines.append(f"  Least Active:   {least_active_rec['period_name']} ({least_active_rec['trades']} trades)")

        # Summary
        lines.append("\nSummary:")
        lines.append(f"  Total Periods:    {total_periods}")
        lines.append(f"  Total Trades:     {total_trades:,}")
        lines.append(f"  Cumulative P/L:   {cum_profit:>+12,.2f}")
        lines.append(f"  Avg P/L/Period:   {avg_profit_per_period:>+12,.2f}")
        lines.append(f"  Total Gains:      {cum_win_amount:>+12,.2f}")
        lines.append(f"  Total Losses:     {cum_loss_amount:>+12,.2f}")
        if best_wr_rec:
            lines.append(f"  Best Win Rate:    {best_wr_rec['win_rate']:.1f}% ({best_wr_rec['period_name']})")
        if worst_wr_rec:
            lines.append(f"  Worst Win Rate:   {worst_wr_rec['win_rate']:.1f}% ({worst_wr_rec['period_name']})")
        lines.append(f"  Final Balance:    {final_balance:>+14,.2f}")

        # Aggregate Drawdown Analysis
        if period_records and any(r.get('max_dd_usd', 0) > 0 for r in period_records):
            lines.append("\nDrawdown Analysis (aggregate across periods):")
            # Cash aggregate
            agg_cash_max_dd_usd = max(r.get('max_dd_usd', 0) for r in period_records)
            agg_cash_max_dd_pct = max(r.get('max_dd_pct', 0) for r in period_records)
            agg_cash_avg_dd_pct = np.mean([r.get('max_dd_pct', 0) for r in period_records])
            agg_cash_best_calmar = max(r.get('calmar_ratio', 0) for r in period_records)
            agg_cash_avg_sharpe = np.mean([r.get('sharpe_ratio', 0) for r in period_records])
            agg_cash_avg_sortino = np.mean([r.get('sortino_ratio', 0) for r in period_records])
            # Portfolio aggregate
            agg_port_max_dd_usd = max(r.get('max_dd_usd_portfolio', r.get('max_dd_usd', 0)) for r in period_records)
            agg_port_max_dd_pct = max(r.get('max_dd_pct_portfolio', r.get('max_dd_pct', 0)) for r in period_records)
            agg_port_avg_dd_pct = np.mean([r.get('max_dd_pct_portfolio', r.get('max_dd_pct', 0)) for r in period_records])
            agg_port_best_calmar = max(r.get('calmar_ratio_portfolio', 0) for r in period_records)
            agg_port_avg_sharpe = np.mean([r.get('sharpe_ratio_portfolio', r.get('sharpe_ratio', 0)) for r in period_records])
            agg_port_avg_sortino = np.mean([r.get('sortino_ratio_portfolio', r.get('sortino_ratio', 0)) for r in period_records])
            lines.append(f"  Cash Max DD ($):     ${agg_cash_max_dd_usd:>12,.2f}")
            lines.append(f"  Cash Max DD (%):        {agg_cash_max_dd_pct:>10.2f}%")
            lines.append(f"  Cash Avg DD (%):        {agg_cash_avg_dd_pct:>10.2f}%")
            lines.append(f"  Cash Best Calmar:        {agg_cash_best_calmar:>10.4f}")
            lines.append(f"  Cash Avg Sharpe:         {agg_cash_avg_sharpe:>10.4f}")
            lines.append(f"  Cash Avg Sortino:        {agg_cash_avg_sortino:>10.4f}")
            lines.append(f"  Port Max DD ($):     ${agg_port_max_dd_usd:>12,.2f}")
            lines.append(f"  Port Max DD (%):        {agg_port_max_dd_pct:>10.2f}%")
            lines.append(f"  Port Avg DD (%):        {agg_port_avg_dd_pct:>10.2f}%")
            lines.append(f"  Port Best Calmar:        {agg_port_best_calmar:>10.4f}")
            lines.append(f"  Port Avg Sharpe:         {agg_port_avg_sharpe:>10.4f}")
            lines.append(f"  Port Avg Sortino:        {agg_port_avg_sortino:>10.4f}")

        # Trade Ledger — use accumulated all_trades from JSON
        lines.append("\nFull Trade Ledger:")
        lines.append(f"{'Period':<14} | {'ID':<18} | {'Symbol':<8} | {'Trigger':<14} | {'Status':<12} | {'Qty':>5} | {'Total Cost':>10} | {'Buy Price':>9} | {'Sell Price':>10} | {'Buy Date':>12} | {'Sell Date':>12} | {'Profit':>9} | {'Balance':>12}")
        lines.append(f"{'-'*14} | {'-'*18} | {'-'*8} | {'-'*14} | {'-'*12} | {'-'*5} | {'-'*10} | {'-'*9} | {'-'*10} | {'-'*12} | {'-'*12} | {'-'*9} | {'-'*12}")
        current_period = getattr(state, "period_name", "Unknown Period")
        sorted_trades = sorted(all_trades.items(), key=lambda x: (x[1].get("_period", ""), x[1].get("buy_timestamp", "")))
        last_period = None
        for tid, t in sorted_trades:
            period = t.get("_period", current_period)
            if period != last_period:
                lines.append(f"\n  >>> {period} <<<")
                last_period = period
            trigger = t.get("sell_trigger", "N/A")
            status = t.get("status", "N/A")
            qty = t.get("share qty", "N/A")
            total_cost = f"{t.get('total cost', 0):,.2f}"
            buy_p = f"{t.get('purchase price', 0):.4f}"
            has_sell = "sell_price" in t and t.get("sell_price") is not None
            has_profit = "profit" in t and t.get("profit") is not None
            sell_price = f"{t.get('sell_price', 0):.4f}" if has_sell else "-"
            buy_ts = str(t.get("buy_timestamp", "N/A"))
            sell_ts = str(t.get("sell_timestamp", "N/A"))
            if has_profit:
                p = t["profit"]
                profit = f"+{p:,.2f}" if p >= 0 else f"-{abs(p):,.2f}"
            else:
                profit = "-"
            bal = t.get("balance after trade", "N/A")
            bal_str = f"{bal:,.2f}" if isinstance(bal, (int, float)) else str(bal)
            lines.append(f"{period:<14} | {tid:<18} | {t.get('symbol', ''):<8} | {trigger:<14} | {status:<12} | {str(qty):>5} | {total_cost:>10} | {buy_p:>9} | {sell_price:>10} | {buy_ts:>12} | {sell_ts:>12} | {profit:>9} | {bal_str:>12}")

        # Join and write entire file: JSON array + all_trades dict + human-readable
        human_text = '\n'.join(lines)
        with open(results_file, 'w') as f:
            f.write(json_section)
            f.write(human_text + '\n')

        # Build and write .md file to results/ directory
        def build_md_content(symbol, thresholds, file_id_name, start_bal, final_balance,
                               total_periods, total_trades, cum_profit, avg_profit_per_period,
                               cum_win_amount, cum_loss_amount, best_rec, worst_rec,
                               best_wr_rec, worst_wr_rec, most_active_rec, least_active_rec,
                               period_records, trade_ledger=None, dd_metrics=None):
            md = []
            md.append("# Forward Test Results\n")
            md.append(f"**Symbol:** {symbol}  ")
            md.append(f"**Specimen ID:** {file_id_name}  ")
            md.append(f"**Start Balance:** ${start_bal:,.2f}  ")
            md.append(f"**Final Balance:** ${final_balance:,.2f}  ")
            md.append("")
            md.append("---")
            md.append("")
            md.append("## Initial Indicators")
            md.append("")
            md.append("### Returns & Deviation")
            md.append("| Setting | Value |")
            md.append("|---------|-------|")
            md.append(f"| ret_1d_strong | {thresholds.get('ret_1d_strong', 'N/A')} |")
            md.append(f"| ret_3d_strong | {thresholds.get('ret_3d_strong', 'N/A')} |")
            md.append(f"| ret_3d_mild | {thresholds.get('ret_3d_mild', 'N/A')} |")
            md.append(f"| ret_5d_mild | {thresholds.get('ret_5d_mild', 'N/A')} |")
            md.append(f"| ema_deviation | {thresholds.get('ema_deviation', 'N/A')} |")
            md.append("")
            md.append("### RSI")
            md.append("| Trend | OB | Bull | Osc | OS |")
            md.append("|-------|-----|------|-----|-----|")
            md.append(f"| Uptrend | {thresholds.get('rsi_ob_uptrend', 'N/A')} | {thresholds.get('rsi_bull_uptrend', 'N/A')} | {thresholds.get('rsi_osc_uptrend', 'N/A')} | {thresholds.get('rsi_os_uptrend', 'N/A')} |")
            md.append(f"| Downtrend | {thresholds.get('rsi_ob_downtrend', 'N/A')} | {thresholds.get('rsi_bear_downtrend', 'N/A')} | {thresholds.get('rsi_osc_downtrend', 'N/A')} | {thresholds.get('rsi_os_downtrend', 'N/A')} |")
            md.append(f"| Range | {thresholds.get('rsi_ob_range', 'N/A')} | {thresholds.get('rsi_bull_range', 'N/A')} | {thresholds.get('rsi_osc_range', 'N/A')} | {thresholds.get('rsi_os_range', 'N/A')} |")
            md.append("")
            md.append("### Bollinger Bands")
            md.append("| Setting | Value |")
            md.append("|---------|-------|")
            md.append(f"| touch_upper | {thresholds.get('bb_touch_upper', 'N/A')} |")
            md.append(f"| approach_upper | {thresholds.get('bb_approach_upper', 'N/A')} |")
            md.append(f"| touch_lower | {thresholds.get('bb_touch_lower', 'N/A')} |")
            md.append(f"| approach_lower | {thresholds.get('bb_approach_lower', 'N/A')} |")
            md.append(f"| bw_squeeze | {thresholds.get('bb_bw_squeeze', 'N/A')} |")
            md.append(f"| bw_surge | {thresholds.get('bb_bw_surge', 'N/A')} |")
            md.append("")
            md.append("### Volume")
            md.append("| Setting | Value |")
            md.append("|---------|-------|")
            md.append(f"| high | {thresholds.get('vol_high', 'N/A')} |")
            md.append(f"| neutral | {thresholds.get('vol_neutral', 'N/A')} |")
            md.append("")
            md.append("### ATR")
            md.append("| Setting | Value |")
            md.append("|---------|-------|")
            md.append(f"| high | {thresholds.get('atr_high', 'N/A')} |")
            md.append(f"| low | {thresholds.get('atr_low', 'N/A')} |")
            md.append("")
            md.append("### Signals")
            md.append("| Setting | Value |")
            md.append("|---------|-------|")
            md.append(f"| strong_buy | {thresholds.get('strong_buy', 'N/A')} |")
            md.append(f"| buy | {thresholds.get('buy', 'N/A')} |")
            md.append(f"| strong_sell | {thresholds.get('strong_sell', 'N/A')} |")
            md.append(f"| sell | {thresholds.get('sell', 'N/A')} |")
            md.append("")
            md.append("---")
            md.append("")
            md.append("## Period Results")
            md.append("")
            md.append("| Period | Trades | Win Rate | P/L | Cash DD($) | Cash DD(%) | Port DD($) | Port DD(%) | Calmar |")
            md.append("|--------|--------|----------|-----|------------|------------|------------|------------|--------|")
            if period_records:
                for rec in period_records:
                    cash_dd_usd = rec.get('max_dd_usd', 0)
                    cash_dd_pct = rec.get('max_dd_pct', 0)
                    port_dd_usd = rec.get('max_dd_usd_portfolio', cash_dd_usd)
                    port_dd_pct = rec.get('max_dd_pct_portfolio', cash_dd_pct)
                    md.append(f"| {rec['period_name']} | {rec['trades']} | {rec['win_rate']:.1f}% | {rec['profit']:+,.2f} | {cash_dd_usd:+.2f} | {cash_dd_pct:.2f}% | {port_dd_usd:+.2f} | {port_dd_pct:.2f}% | {rec.get('calmar_ratio', 0):.4f} |")
            else:
                md.append("| No periods recorded yet | — | — | — | — | — | — |")
            md.append("")
            md.append("---")
            md.append("")
            md.append("## Per-Period Review")
            md.append("")
            if best_rec:
                md.append(f"- **Best P/L:** {best_rec['period_name']} (+{best_rec['profit']:,.2f}, {best_rec['win_rate']:.1f}% WR)")
            if worst_rec:
                md.append(f"- **Lowest P/L:** {worst_rec['period_name']} ({worst_rec['profit']:,.2f}, {worst_rec['win_rate']:.1f}% WR)")
            if best_wr_rec:
                md.append(f"- **Best Win Rate:** {best_wr_rec['period_name']} ({best_wr_rec['win_rate']:.1f}%)")
            if worst_wr_rec:
                md.append(f"- **Worst Win Rate:** {worst_wr_rec['period_name']} ({worst_wr_rec['win_rate']:.1f}%)")
            if most_active_rec:
                md.append(f"- **Most Active:** {most_active_rec['period_name']} ({most_active_rec['trades']} trades)")
            if least_active_rec:
                md.append(f"- **Least Active:** {least_active_rec['period_name']} ({least_active_rec['trades']} trades)")
            md.append("")
            md.append("---")
            md.append("")
            md.append("## Summary")
            md.append("")
            md.append("| Metric | Value |")
            md.append("|--------|-------|")
            md.append(f"| Total Periods | {total_periods} |")
            md.append(f"| Total Trades | {total_trades:,} |")
            md.append(f"| Cumulative P/L | {cum_profit:+,.2f} |")
            md.append(f"| Avg P/L/Period | {avg_profit_per_period:+,.2f} |")
            md.append(f"| Total Gains | {cum_win_amount:+,.2f} |")
            md.append(f"| Total Losses | {cum_loss_amount:+,.2f} |")
            if best_wr_rec:
                md.append(f"| Best Win Rate | {best_wr_rec['win_rate']:.1f}% ({best_wr_rec['period_name']}) |")
            if worst_wr_rec:
                md.append(f"| Worst Win Rate | {worst_wr_rec['win_rate']:.1f}% ({worst_wr_rec['period_name']}) |")
            md.append(f"| Final Balance | {final_balance:+,.2f} |")
            md.append("")

            # Aggregate Drawdown Analysis
            if period_records and any(r.get('max_dd_usd', 0) > 0 for r in period_records):
                md.append("---")
                md.append("")
                md.append("## Aggregate Drawdown Analysis")
                md.append("")
                # Cash aggregate
                agg_cash_max_dd_usd = max(r.get('max_dd_usd', 0) for r in period_records)
                agg_cash_max_dd_pct = max(r.get('max_dd_pct', 0) for r in period_records)
                agg_cash_avg_dd_pct = float(np.mean([r.get('max_dd_pct', 0) for r in period_records]))
                agg_cash_best_calmar = max(r.get('calmar_ratio', 0) for r in period_records)
                agg_cash_avg_sharpe = float(np.mean([r.get('sharpe_ratio', 0) for r in period_records]))
                agg_cash_avg_sortino = float(np.mean([r.get('sortino_ratio', 0) for r in period_records]))
                # Portfolio aggregate
                agg_port_max_dd_usd = max(r.get('max_dd_usd_portfolio', r.get('max_dd_usd', 0)) for r in period_records)
                agg_port_max_dd_pct = max(r.get('max_dd_pct_portfolio', r.get('max_dd_pct', 0)) for r in period_records)
                agg_port_avg_dd_pct = float(np.mean([r.get('max_dd_pct_portfolio', r.get('max_dd_pct', 0)) for r in period_records]))
                agg_port_best_calmar = max(r.get('calmar_ratio_portfolio', 0) for r in period_records)
                agg_port_avg_sharpe = float(np.mean([r.get('sharpe_ratio_portfolio', r.get('sharpe_ratio', 0)) for r in period_records]))
                agg_port_avg_sortino = float(np.mean([r.get('sortino_ratio_portfolio', r.get('sortino_ratio', 0)) for r in period_records]))
                md.append("| Metric | Cash | Portfolio |")
                md.append("|--------|------|-----------|")
                md.append(f"| Max Drawdown ($) | {agg_cash_max_dd_usd:,.2f} | {agg_port_max_dd_usd:,.2f} |")
                md.append(f"| Max Drawdown (%) | {agg_cash_max_dd_pct:.2f}% | {agg_port_max_dd_pct:.2f}% |")
                md.append(f"| Avg Drawdown (%) | {agg_cash_avg_dd_pct:.2f}% | {agg_port_avg_dd_pct:.2f}% |")
                md.append(f"| Best Calmar Ratio | {agg_cash_best_calmar:.4f} | {agg_port_best_calmar:.4f} |")
                md.append(f"| Avg Sharpe Ratio | {agg_cash_avg_sharpe:.4f} | {agg_port_avg_sharpe:.4f} |")
                md.append(f"| Avg Sortino Ratio | {agg_cash_avg_sortino:.4f} | {agg_port_avg_sortino:.4f} |")
                md.append("")

            md.append("---")
            md.append("")
            md.append("## Trade Ledger")
            md.append("")
            md.append("| Period | ID | Symbol | Sell Trigger | Status | Qty | Total Cost | Buy Price | Sell Price | Buy Date | Sell Date | Profit | Balance |")
            md.append("|--------|----|--------|--------------|--------|-----|------------|-----------|------------|----------|-----------|--------|---------|")
            sorted_md_trades = sorted(all_trades.items(), key=lambda x: (x[1].get("_period", ""), x[1].get("buy_timestamp", "")))
            last_md_period = None
            for tid, t in sorted_md_trades:
                period = t.get("_period", current_period)
                if period != last_md_period:
                    md.append(f"| **{period}** |  |  |  |  |  |  |  |  |  |  |  |")
                    last_md_period = period
                trigger = t.get("sell_trigger", "N/A")
                status = t.get("status", "N/A")
                qty = t.get("share qty", "N/A")
                total_cost = f"{t.get('total cost', 0):,.2f}"
                buy_p = f"{t.get('purchase price', 0):.4f}"
                has_sell = "sell_price" in t and t.get("sell_price") is not None
                has_profit = "profit" in t and t.get("profit") is not None
                sell_price = f"{t.get('sell_price', 0):.4f}" if has_sell else "-"
                buy_ts = str(t.get("buy_timestamp", "N/A"))
                sell_ts = str(t.get("sell_timestamp", "N/A"))
                if has_profit:
                    p = t["profit"]
                    profit = f"+{p:,.2f}" if p >= 0 else f"-{abs(p):,.2f}"
                else:
                    profit = "-"
                bal = t.get("balance after trade", "N/A")
                bal_str = f"{bal:,.2f}" if isinstance(bal, (int, float)) else str(bal)
                md.append(f"| {period} | {tid[:18]} | {t.get('symbol', '')} | {trigger} | {status} | {qty} | {total_cost} | {buy_p} | {sell_price} | {buy_ts} | {sell_ts} | {profit} | {bal_str} |")
            md.append("")
            md.append("---")
            md.append("")
            md.append("## Raw Period Data")
            md.append("")
            md.append("<details>")
            md.append("<summary>Click to expand raw JSON data</summary>")
            md.append("")
            md.append("```json")
            md.append(json.dumps(period_records, indent=2))
            md.append("```")
            md.append("</details>")
            md.append("")
            return '\n'.join(md)

        symbol = state.trade_ledger[next(iter(state.trade_ledger))]["symbol"] if state.trade_ledger else "N/A"
        safe_symbol = symbol.replace("/", "_")
        md_file = os.path.join('results', f"{safe_symbol}-{file_id_name}-forward_test_results.md")
        os.makedirs('results', exist_ok=True)
        md_content = build_md_content(safe_symbol, thresholds, file_id_name, start_bal, final_balance,
                                        total_periods, total_trades, cum_profit, avg_profit_per_period,
                                        cum_win_amount, cum_loss_amount, best_rec, worst_rec,
                                        best_wr_rec, worst_wr_rec, most_active_rec, least_active_rec,
                                        period_records, state.trade_ledger, state.drawdown)
        with open(md_file, 'w') as f:
            f.write(md_content)

    elif evaluation_type == "backtest":
        print(f"\n{box_sep}")
        print(c("  ┃  🚀  B A C K T E S T   C O M P L E T E  🚀  ┃", "bright_yellow"))
        print(c("  ┃" + " " * 60 + "┃", "bright_cyan"))
        print(c("  ┃" + f"  Total Trades: {state.buys_ran + state.sells_ran}  |  P/L: {state.profit:>+12,.4f}  ┃".ljust(62), profit_color))
        print(f"{box_bot}\n")

        # --- Overview ---
        print(c("  ║  TRADE OVERVIEW", "bright_cyan"))
        print(f"  {mid_sep}")
        print(f"    {c('Total Buys:', 'bright_white'):>14} {state.buys_ran:<5}")
        print(f"    {c('Total Sells:', 'bright_white'):>14} {state.sells_ran:<5}")
        print(f"    {c('Active Trades:', 'bright_white'):>14} {len(active):<5}")
        print(f"    {c('Win Rate:', 'bright_white'):>14} {win_rate:.1f}%")

        # --- Financial Summary ---
        print(c("\n  ║  FINANCIAL SUMMARY", "bright_cyan"))
        print(f"  {mid_sep}")
        print(f"    {c('Starting Balance:', 'bright_white'):>18} {c(f'{state.balance - state.profit:>14,.4f}', 'bright_white')}")
        print(f"    {c('Current Balance:', 'bright_white'):>18} {c(f'{state.balance:>14,.4f}', 'bright_cyan')}")
        print(f"    {c('Total P/L:', 'bright_white'):>18} {c(f'{state.profit:>+14,.4f}', profit_color)}")
        if total_win_amount or total_loss_amount:
            print(f"    {c('Total Gains:', 'bright_white'):>18} {c(f'{total_win_amount:>+14,.4f}', gain_color)}")
            print(f"    {c('Total Losses:', 'bright_white'):>18} {c(f'{total_loss_amount:>+14,.4f}', loss_color_val)}")

        # --- Risk Metrics (Drawdown) ---
        cash_dd = state.drawdown.get("cash", {}) if state.drawdown else {}
        portfolio_dd = state.drawdown.get("portfolio", {}) if state.drawdown else {}
        if cash_dd and cash_dd.get('num_bars', 0) > 0:
            print(c("\n  ║  RISK METRICS", "bright_cyan"))
            print(f"  {mid_sep}")

            cash_dd_usd = cash_dd.get('max_dd_usd', 0)
            port_dd_usd = portfolio_dd.get('max_dd_usd', 0)
            dd_color = "bright_red" if cash_dd_usd > 0 else "bright_white"
            print(f"    {c('Max Drawdown ($):', 'bright_white'):>18} {c(f'${cash_dd_usd:>12,.2f}', dd_color)}  |  {c(f'${port_dd_usd:>12,.2f}', dd_color)}")
            print(f"    {'':>18} {'(Cash)':<12}  {'(Portfolio)':<12}")

            cash_dd_pct = cash_dd.get('max_dd_pct', 0)
            port_dd_pct = portfolio_dd.get('max_dd_pct', 0)
            print(f"    {c('Max Drawdown (%):', 'bright_white'):>18} {c(f'{cash_dd_pct:>10.2f}%', dd_color)}  |  {c(f'{port_dd_pct:>10.2f}%', dd_color)}")

            cash_dd_dur = cash_dd.get('max_dd_duration_bars', 0)
            port_dd_dur = portfolio_dd.get('max_dd_duration_bars', 0)
            print(f"    {c('Max DD Duration:', 'bright_white'):>18} {c(f'{cash_dd_dur:>10} bars', 'bright_white')}  |  {c(f'{port_dd_dur:>10} bars', 'bright_white')}")

            cash_calmar = cash_dd.get('calmar_ratio', 0)
            port_calmar = portfolio_dd.get('calmar_ratio', 0)
            cash_sortino = cash_dd.get('sortino_ratio', 0)
            port_sortino = portfolio_dd.get('sortino_ratio', 0)
            cash_sharpe = cash_dd.get('sharpe_ratio', 0)
            port_sharpe = portfolio_dd.get('sharpe_ratio', 0)
            ratio_color = "bright_green" if cash_sharpe > 0 else "bright_red"
            print(f"    {c('Calmar Ratio:', 'bright_white'):>18} {c(f'{cash_calmar:>10.4f}', ratio_color)}  |  {c(f'{port_calmar:>10.4f}', ratio_color)}")
            print(f"    {c('Sortino Ratio:', 'bright_white'):>18} {c(f'{cash_sortino:>10.4f}', ratio_color)}  |  {c(f'{port_sortino:>10.4f}', ratio_color)}")
            print(f"    {c('Sharpe Ratio:', 'bright_white'):>18} {c(f'{cash_sharpe:>10.4f}', ratio_color)}  |  {c(f'{port_sharpe:>10.4f}', ratio_color)}")

            cash_var95 = cash_dd.get('var_95', 0)
            port_var95 = portfolio_dd.get('var_95', 0)
            cash_var99 = cash_dd.get('var_99', 0)
            port_var99 = portfolio_dd.get('var_99', 0)
            cash_ulcer = cash_dd.get('ulcer_index', 0)
            port_ulcer = portfolio_dd.get('ulcer_index', 0)
            print(f"    {c('VaR (95%):', 'bright_white'):>18} {c(f'{cash_var95:>10.2f}%', 'bright_white')}  |  {c(f'{port_var95:>10.2f}%', 'bright_white')}")
            print(f"    {c('VaR (99%):', 'bright_white'):>18} {c(f'{cash_var99:>10.2f}%', 'bright_white')}  |  {c(f'{port_var99:>10.2f}%', 'bright_white')}")
            print(f"    {c('Ulcer Index:', 'bright_white'):>18} {c(f'{cash_ulcer:>10.4f}', 'bright_white')}  |  {c(f'{port_ulcer:>10.4f}', 'bright_white')}")

        # --- Wins ---
        if wins:
            print(c(f"\n  ║  ✅ WINS ({win_count})", "bright_green"))
            print(f"  {mid_sep}")
            for tid, t in wins:
                buy_p = t["purchase price"]
                sell_p = t["sell_price"]
                pr = t["profit"]
                qty = t["share qty"]
                total_cost = t["total cost"]
                buy_ts = t.get("buy_timestamp", "N/A")
                sell_ts = t.get("sell_timestamp", "N/A")
                bal = t.get("balance after trade", "N/A")
                bal_str = f"{bal:>12,.4f}" if isinstance(bal, (int, float)) else str(bal)
                print(f"    {tid[:8]}...  | {t['symbol']:<8} | {qty} shares | Buy: {c(f'{buy_p:>8.4f}', 'white')}  >  Sell: {c(f'{sell_p:>8.4f}', 'cyan')}  | Total: {c(f'{total_cost:>8.4f}', 'white')}  | {c(f'Buy: {buy_ts}', 'bright_white')}  >  {c(f'Sell: {sell_ts}', 'cyan')}  | {c(f'Profit: {pr:>+9.4f}', 'bright_green')}  | Balance: {c(bal_str, 'bright_cyan')}")

        # --- Losses ---
        if losses:
            print(c(f"\n  ║  ❌ LOSSES ({loss_count})", "bright_red"))
            print(f"  {mid_sep}")
            for tid, t in losses:
                buy_p = t["purchase price"]
                sell_p = t["sell_price"]
                pr = t["profit"]
                qty = t["share qty"]
                total_cost = t["total cost"]
                buy_ts = t.get("buy_timestamp", "N/A")
                sell_ts = t.get("sell_timestamp", "N/A")
                bal = t.get("balance after trade", "N/A")
                bal_str = f"{bal:>12,.4f}" if isinstance(bal, (int, float)) else str(bal)
                print(f"    {tid[:8]}...  | {t['symbol']:<8} | {qty} shares | Buy: {c(f'{buy_p:>8.4f}', 'white')}  >  Sell: {c(f'{sell_p:>8.4f}', 'cyan')}  | Total: {c(f'{total_cost:>8.4f}', 'white')}  | {c(f'Buy: {buy_ts}', 'bright_white')}  >  {c(f'Sell: {sell_ts}', 'cyan')}  | {c(f'Profit: {pr:>+9.4f}', 'bright_red')}  | Balance: {c(bal_str, 'bright_cyan')}")

        # --- Active Trades ---
        if active:
            print(c(f"\n  ║  ⏳ ACTIVE TRADES ({len(active)})", "bright_yellow"))
            print(f"  {mid_sep}")
            for tid, t in active:
                buy_p = t["purchase price"]
                cur_p = t["price"]
                unrealized = cur_p - buy_p
                u_color = "bright_green" if unrealized >= 0 else "bright_red"
                qty = t["share qty"]
                total_cost = t["total cost"]
                buy_ts = t.get("buy_timestamp", "N/A")
                print(f"    {tid[:8]}...  | {t['symbol']:<8} | {qty} shares | Buy: {c(f'{buy_p:>8.4f}', 'white')}  | Current: {c(f'{cur_p:>8.4f}', 'cyan')}  | Total: {c(f'{total_cost:>8.4f}', 'white')}  | {c(f'Buy: {buy_ts}', 'bright_white')}  | {c(f'Unrealized: {unrealized:>+9.4f}', u_color)}")

        # --- Ledger Table ---
        print(c("\n  ║  FULL LEDGER", "bright_cyan"))
        print(f"  {mid_sep}")
        hdr = c(f"    {'ID':<18} | {'Symbol':<8} | {'Status':<12} | {'Qty':>5} | {'Total Cost':>10} | {'Buy Price':>9} | {'Sell Price':>10} | {'Buy Date':>12} | {'Sell Date':>12} | {'Profit':>9} | {'Balance':>12}", "bright_white")
        print(hdr)
        print(f"    {'-'*18} | {'-'*8} | {'-'*12} | {'-'*5} | {'-'*10} | {'-'*9} | {'-'*10} | {'-'*12} | {'-'*12} | {'-'*9} | {'-'*12}")
        for tid, t in state.trade_ledger.items():
            if t["status"] == "SOLD":
                status_color = "bright_green" if t.get("profit", 0) >= 0 else "bright_red"
            else:
                status_color = "bright_yellow"
            has_sell = "sell_price" in t and t["sell_price"] is not None
            has_profit = "profit" in t and t["profit"] is not None

            sell_price = f"{t['sell_price']:>9.4f}" if has_sell else "        -"
            p = f"{t['profit']:>+9.4f}" if has_profit else "        -"
            p_color = "bright_green" if has_profit and t["profit"] >= 0 else ("bright_red" if has_profit else "bright_white")
            sp_color = "cyan" if has_sell else "bright_white"
            buy_p = t["purchase price"]
            st = f"{t['status']:<12}"
            qty = t.get("share qty", "N/A")
            total_cost = f"{t.get('total cost', 0):>10.4f}"
            buy_ts = str(t.get("buy_timestamp", "N/A"))
            sell_ts = str(t.get("sell_timestamp", "N/A"))
            bal = t.get("balance after trade", "N/A")
            bal_str = f"{bal:>12,.4f}" if isinstance(bal, (int, float)) else str(bal)
            print(f"    {tid:<18} | {t['symbol']:<8} | {c(st, status_color)} | {str(qty):>5} | {c(total_cost, 'white')} | {c(f'{buy_p:>9.4f}', 'white')} | {c(sell_price, sp_color)} | {c(buy_ts, 'bright_white')} | {c(sell_ts, 'cyan')} | {c(p, p_color)} | {c(bal_str, 'bright_cyan')}")

        print(f"\n{box_sep}\n")
        print()



def execute_trades(df,symbol,state,evaluation_type, trade_for):

    for row in df.itertuples():
        #print(state.trade_ledger)
        #print(f"hi {ts}")
        #import pandas
        #state_ledger_np = pandas.DataFrame(state.trade_ledger)
        #print(state_ledger_np)
        #print(row.id)
        ts = row.Index
        print(f"ROW: {row}")
        date = ts.date()
        action = row.action
        open = row.open
        close = row.close
        high = row.high
        atr_val = row.atr
        sim_tied_capital = state.capital_in_active # keep that drawdown risk low
        print(date, row.action, open)
        # SL/TP check — iterate active trades in-place, zero allocations
        if evaluation_type == "backtest":
            for tid in list(state.txid):
                if tid in state.trade_ledger:
                    t = state.trade_ledger[tid]
                    if t["stop_loss"] >= close: # stop loss trigger
                        #print(f'{date} stop loss: {tid}, value: {t["stop_loss"]}, close: {close}')
                        # Close the trade — removes from txid and ledger
                        if evaluation_type == "backtest":
                            state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, _ = \
                                trade.backtest_trade(symbol, open, "STRONG SELL", "STOP LOSS", date, tid, state, atr_val)
                        state.txid.remove(tid)
                    elif t["take_profit"] <= open: # take profit trigger
                        #print(f'{date} take profit: {tid}, value: {t["take_profit"]}, open: {open}')
                        if evaluation_type == "backtest":
                            state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, _ = \
                            trade.backtest_trade(symbol, open, "STRONG SELL", "TAKE PROFIT", date, tid, state, atr_val)
                        state.txid.remove(tid)

        if action in config.buy_triggers: # BUY or STRONG BUY
            if evaluation_type == "backtest" and sim_tied_capital <= (state.balance * config.drawdown_risk): #keep drawdown risk in check during backtest
                state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, trade_id = trade.backtest_trade(symbol, open, action, "TRADE SIGNAL", date, None, state, atr_val)
                if trade_id is not None:
                    #log_lines.append(f"BUY DETECTED FOR {state.txid}, {state.balance}")
                    state.txid.append(trade_id)
            elif evaluation_type == "paper-trade":
                print(f"Buy Signal {open}")
                trade.alpaca_trade(symbol,"BUY",close, atr_val, trade_for)
            #in_position = True
        elif action in config.sell_triggers: # SELL or STRONG SELL
            if evaluation_type == "backtest" and len(state.txid) > 0:
                state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, trade_id = trade.backtest_trade(symbol, open, action, "TRADE SIGNAL", date, state.txid[0], state, atr_val)
                state.txid.pop(0)  # ← remove the closed trade from the FIFO queue
                # Compute unrealized P/L of all active trades at current bar's close price
                unrealized_pnl = sum(
                    (close - t["purchase price"]) * t["share qty"]
                    for t in state.trade_ledger.values()
                    if t.get("status") == "active trade"
                )
                portfolio_value = state.balance + unrealized_pnl
                state.equity_curve.append((ts, state.balance, portfolio_value))
            elif evaluation_type == "paper-trade":
                print(f"Sell Signal {open}")
                trade.alpaca_trade(symbol,"SELL",close, atr_val,trade_for)

def compute_signals(request_params,bars,symbol,thresholds, evaluation_type):
    print("Beginning Trade evaluation")
    #print(f"Thresholds: {thresholds}")
    # Convert BarSet → DataFrame if needed
    
    if not isinstance(bars, pd.DataFrame):
        bars = bars.df

    print(f'BARS IN COMPUTE SIGNALS: {bars}')

    if thresholds == "":
        thresholds = config.indicator_thresholds
    #test_logger = get_backtest_logger(symbol)

    tf_str = str(request_params.timeframe)  # e.g., '1 Day'

    periods = config.period_map.get(tf_str, config.period_map[config.period])
    volume = calculations.calculateVolume(bars, window=periods["volume"])
    rsi = calculations.calculateRSI(bars, period=periods["rsi"])
    macd, macd_signal, macd_hist = calculations.calculateMACD(bars, periods["macd_fast"], periods["macd_slow"], periods["macd_signal"])
    bb_upper, bb_mid, bb_lower, bb_distance, bb_median_distance_from_upper, bb_median_distance_from_lower, bb_bandwidth, bb_bandwidth_max, bb_bandwidth_min, bb_bandwidth_avg, bb_sma_position = calculations.calculateBollingerBands(bars, period=periods["bb"])
    atr = calculations.calculateATR(bars, period=periods["atr"])
    sma, ema, cma, ten_ema, ten_prev_ema, twenty_ema, prev_twenty_ema, fifty_ema, prev_fifty_ema, two_hundred_ema = calculations.calculateMovingAverages(bars, window=periods["sma"],
    ema_fast=periods.get("ema_fast", 10),
    ema_slow=periods.get("ema_slow", 200))

    # Print daily indicator values one-by-one for backtesting

## Lets try to vectorize this instead...
# Before the loop - extract all indicators into a DataFrame once
    timestamps = bars.index.get_level_values('timestamp').unique()
    df = pd.DataFrame(index=timestamps)
    df['id'] = thresholds['id']
    df['open'] = bars.xs(symbol, level='symbol')['open']
    df['close'] = bars.xs(symbol, level='symbol')['close']
    df['high'] = bars.xs(symbol, level='symbol')['high']
    df['low'] = bars.xs(symbol, level='symbol')['low']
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
    sma = df['sma']
    df['ret_1d'] = (close - close.shift(1)) / close.shift(1) * 100
    df['ret_3d'] = (close - close.shift(3)) / close.shift(3) * 100
    df['ret_5d'] = (close - close.shift(5)) / close.shift(5) * 100

    trend_t = thresholds
    dev_smooth_window = periods.get("ema_dev_smooth", 10)
    raw_ema_dev = df['ten_ema'].sub(df['two_hundred_ema']).abs() / df['two_hundred_ema'].abs() * 100
    ema_dev = raw_ema_dev.rolling(window=dev_smooth_window).mean()
    #ema_dev = df['ten_ema'].sub(df['two_hundred_ema']).abs() / df['two_hundred_ema'].abs() * 100


    below_sma = (close < sma).astype(int)  # 1 if below, 0 if not
    consecutive_5_below_sma = below_sma.rolling(5).sum() >= 5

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
    
    if evaluation_type == "paper-trade" or evaluation_type == "forward-test" or config.timeframe == TimeFrame.Minute:
    # It is observed that GA trained on this becomes potentially too conservative in gathering training data. Whenever we train the GA on more risky trades, then fit the training with trend constraints, it produces significantly higher trades. We will train it on a simpler logic, then trade with constraints measuring direction to volume magnitude
        mask_floor = consecutive_5_below_sma & ~positions.isin(('STRONG UPTREND', 'UPTREND', 'STRONG DOWNTREND'))
        positions[mask_floor] = 'DOWNTREND'
        
        
    df['position'] = positions

    ###################################################################################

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


    ###################################################################################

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

    ###################################################################################

    # ATR
    volatility_score += np.where(df['atr'] > atr_t['atr_high'], 1, 0)
    volatility_score += np.where(df['atr'] < atr_t['atr_low'], -1, 0)

    ###################################################################################

    # MACD crosses
    volatility_score += np.where((df['macd_signal'] <= df['macd']) & (df['macd_sig_prev'] >= df['macd_prev']), 1, 0)
    volatility_score += np.where((df['macd_signal'] >= df['macd']) & (df['macd_sig_prev'] <= df['macd_prev']), -1, 0)
    volatility_score += np.where((df['macd'] > 0) & (df['macd_prev'] < 0), 1, 0)
    volatility_score += np.where((df['macd'] < 0) & (df['macd_prev'] > 0), -1, 0)

    df['volatility_score'] = volatility_score

    # Trend score from position
    trend_score = np.select([
        df['position'] == 'STRONG UPTREND',
        df['position'] == 'UPTREND',
        df['position'] == 'RANGING',
        df['position'] == 'DOWNTREND',
        df['position'] == 'STRONG DOWNTREND',
    ], [2, 1, 0, -1, -2], default=0).astype(float)

    ###################################################################################

    # Volume score
    # It is observed that GA trained on this becomes potentially too conservative in gathering training data. Whenever we train the GA on more risky trades, then fit the training with trend constraints, it produces significantly higher trades. We will train it on a simpler logic without direction awareness, then trade with constraints measuring direction to volume magnitude
    df['volume_score'] = {}
    #print(evaluation_type)
    
    if evaluation_type == "backtest" and config.timeframe != TimeFrame.Minute:
        vol_score_final = np.where(df['volume'] >= vol_t['vol_high'], 1,
        np.where(df['volume'] < vol_t['vol_neutral'], -1, 0))
        df['volume_score'] = vol_score_final
        #print(vol_score_final)
        #print('using non volume magnitude')
        
        
    elif evaluation_type == "paper-trade" or evaluation_type == "forward-test" or config.timeframe == TimeFrame.Minute:
        print("using volume magnitude")
    # Volume score follows trend direction, magnitude from volume
        vol_magnitude = np.where(df['volume'] >= vol_t['vol_high'], 1,
            np.where(df['volume'] < vol_t['vol_neutral'], 0.5, 0))
        df['volume_score'] = vol_magnitude * np.sign(trend_score)
    #print(df['volume_score'])
    ###################################################################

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
    #print()
    #print(f"{thresholds['id']} complete")
    #print("=" * 50)

    latest = df.iloc[-1]
    if evaluation_type == 'paper-trade':
        print(f"Date: {latest.name}")
        print(f"OHLC: O={latest['open']:.4f} H={latest['high']:.4f} L={latest['low']:.4f} C={latest['close']:.4f} | Vol={latest['volume']:.4f}")
        print(f"TRADE SCORE: {latest['trade_score']:.2f}")
        print(f"TREND SCORE: {latest['trend_score']:.2f}")
        print(f"VOLUME SCORE: {latest['volume_score']:.2f}")
        print(f"VOLATILITY SCORE: {latest['volatility_score']:.2f}")
        print(f"SMA: {latest['sma']:.4f} | EMA: {latest['ema']:.4f} | CMA: {latest['cma']:.4f} | 10 EMA: {latest['ten_ema']:.4f} | 20 EMA: {latest['twenty_ema']:.4f} | 50 EMA: {latest['fifty_ema']:.4f} | 200 EMA: {latest['two_hundred_ema']:.4f}")
        print(f"BB:  U={latest['bb_upper']:.4f} M={latest['bb_middle']:.4f} L={latest['bb_lower']:.4f}")
        print(f"TREND MOVEMENT: {latest['position']}")
        print(f"RSI: {latest['rsi']:.2f}")
        print(f"MACD: {latest['macd']:.4f} | Signal: {latest['macd_signal']:.4f} | Hist: {latest['macd_hist']:.4f}")
        print(f"ATR: {latest['atr']:.4f}")
        print(f"VOLUME: {latest['volume']:.4f}")
        print(f"Action to Take: {latest['action']}")
    return df

def stock_evaluation(thresholds,genetic_test_file,symbol,evaluation_type,bars, timeframe, evaluation_range, period_name="Unknown Period"):
    #### SYMBOL ####
    dailyValues = {"time":[],}
    print(config.timeframe)
    start_year, start_month, start_day = config.start_year, config.start_month, config.start_day
    end_year, end_month, end_day = config.end_year, config.end_month, config.end_day
    if evaluation_range is not None:
        start_year, start_month, start_day = evaluation_range[0][0], evaluation_range[0][1], evaluation_range[0][2]
        end_year, end_month, end_day = evaluation_range[1][0], evaluation_range[1][1], evaluation_range[1][2]
    request_params = StockBarsRequest(
                            symbol_or_symbols=[symbol],
                            timeframe=config.timeframe,
                            start=datetime(start_year, start_month, start_day),
                            end=datetime(end_year, end_month, end_day)
                     )
    state = config.new_config()
    state.period_name = period_name
    if bars is None:
        bars = stock_client.get_stock_bars(request_params)
    # convert to dataframe
    trade.trade_evaluation(request_params, bars, symbol, thresholds, genetic_test_file,state,evaluation_type, "stock")

def crypto_evaluation(thresholds,genetic_test_file,symbol,execution_mode,bars, timeframe, evaluation_range, period_name="Unknown Period"):
    #### SYMBOL ####
    dailyValues = {"time":[],}
    print(f"TRADE TYPE: {execution_mode}")
    start_year, start_month, start_day = config.start_year, config.start_month, config.start_day
    end_year, end_month, end_day = config.end_year, config.end_month, config.end_day
    if evaluation_range is not None:
        start_year, start_month, start_day = evaluation_range[0][0], evaluation_range[0][1], evaluation_range[0][2]
        end_year, end_month, end_day = evaluation_range[1][0], evaluation_range[1][1], evaluation_range[1][2]
    request_params = CryptoBarsRequest(
                            symbol_or_symbols=[symbol],
                            timeframe=config.timeframe,
                            start=datetime(start_year, start_month, start_day),
                            end=datetime(end_year, end_month, end_day)
                     )
    state = config.new_config()
    state.period_name = period_name
    if bars is None:
        bars = crypto_client.get_crypto_bars(request_params)

    # convert to dataframe
    print(f'BARS: {bars}')
    print(execution_mode)
    trade.trade_evaluation(request_params,bars,symbol,thresholds, genetic_test_file,state,execution_mode, "crypto")

# evaluation type such as backtest and paper-trade
def trade_evaluation(request_params, bars, symbol, thresholds, genetic_test_file, state, execution_mode, trade_for):
    print("yo - trade eval")
    print(execution_mode,trade_for)
    df = compute_signals(request_params,bars,symbol,thresholds, execution_mode)
    if execution_mode == "paper-trade":
        print("we paper trading gang")
        print(df.tail(1))
        execute_trades(df.tail(1),symbol,state,"paper-trade",trade_for)
    elif execution_mode == "backtest" or execution_mode == "forward-test":
        #print("we backtesting gang")
        execute_trades(df,symbol,state,"backtest",trade_for)

        # Compute drawdown metrics from equity curve
        if state.equity_curve and execution_mode in ("backtest", "forward-test"):
            timestamps = [p[0] for p in state.equity_curve]
            cash_values = [p[1] for p in state.equity_curve]
            portfolio_values = [p[2] for p in state.equity_curve]

            cash_equity = drawdown.compute_equity_curve(timestamps, cash_values)
            portfolio_equity = drawdown.compute_equity_curve(timestamps, portfolio_values)

            state.drawdown = {
                "cash": drawdown.compute_drawdown_metrics(
                    cash_equity, timeframe=config.timeframe_file_name, risk_free_rate=config.risk_free_rate, trade_for=trade_for
                ),
                "portfolio": drawdown.compute_drawdown_metrics(
                    portfolio_equity, timeframe=config.timeframe_file_name, risk_free_rate=config.risk_free_rate, trade_for=trade_for
                ),
            }
    #elif evaluation_type == "forward-test":
    else:
        print(f"Evaluation type not found: {execution_mode}")
    if len(state.trade_ledger) > 0:
        if execution_mode == "backtest" or execution_mode == "forward-test":
            wins, losses, active, win_count, loss_count, win_rate, total_win_amount, total_loss_amount = trade.get_trade_data(state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran)
            #trade.record_trial_run(wins, losses, active, win_count, loss_count, win_rate, total_win_amount, total_loss_amount, thresholds, state)
            if genetic_test_file != "":
                trade.record_specimen_run(wins, losses, active, win_count, loss_count, win_rate, total_win_amount, total_loss_amount, thresholds, state, genetic_test_file)
            else:
                trade.print_trade_summary(wins, losses, active, win_count, loss_count, win_rate, total_win_amount, total_loss_amount, state, execution_mode, thresholds)
                #elif evaluation_type == "paper-trade":
            #print()
            #trade here
