import uuid
import config
import csv
import os
import re
import threading
import genetic_testing

def get_active_trades(ledger):
    active_trades = {}
    active_trade_count = 0
    for key, trades in ledger.items():
        if trades["status"] == "active trade":
            active_trades[key] = trades.copy()
            active_trade_count += 1
    return active_trades, active_trade_count

def backtest_trade(symbol, current_price, action, timestamp, trade_id, state):
    active_trades, active_trade_total = get_active_trades(state.trade_ledger)
    max_shares = int(state.balance / current_price)
    target_position_value = state.balance * config.risk_per_trade_pct
    shares = min(max_shares, (target_position_value / current_price))
    effective_buy_price = current_price * (1 + config.slippage_pct)
    total_cost = effective_buy_price * shares
    stop_loss = current_price - (current_price * config.stop_loss)
    take_profit = current_price + (current_price * config.take_profit)
    #print(f"Shares u could buy: {shares}")

    if config.max_active_trades > active_trade_total and (action == "BUY" or action == "STRONG BUY"):
        trade_id = str(uuid.uuid4())
        #purchase_price = effective_buy_price * config.shares_purchase_qty
        if total_cost > state.balance:
            # Buy what we can afford
            shares = float((state.balance) / effective_buy_price)
            print(shares)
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
                "purchase price": effective_buy_price,
                "total cost": total_cost,
                "stop_loss": stop_loss,
                "take_profit": take_profit,
                "balance after trade": state.balance - total_cost
            }
            state.balance -= total_cost
            state.buys_ran += 1
        return state.trade_ledger, state.balance, state.profit, state.buys_ran, state.sells_ran, trade_id

    if (action == "SELL" or action == "STRONG SELL") and len(active_trades) > 0:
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
            'losses', 'win_rate', 'active_trades' ,'total_win_amount', 'total_loss_amount', 'fitness_score']

    # Append all indicator threshold keys as additional CSV columns
    header.extend([k for k, v in flat])

    total_trades = state.buys_ran + state.sells_ran

    fitness_score = genetic_testing.compute_fitness(win_count,loss_count,total_win_amount,total_loss_amount, total_trades,state.profit,win_rate)
    # Base trading stats values
    data = (thresholds['id'], symbol, state.profit, total_trades, state.buys_ran, state.sells_ran, win_count, loss_count, win_rate, len(active), total_win_amount, total_loss_amount,fitness_score)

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

def print_trade_summary(wins, losses, active, win_count, loss_count, win_rate, total_win_amount, total_loss_amount, state):
    """Pretty-print trade summary at the end of a backtest."""
    sep = c("=" * 64, "bright_cyan")
    thin_sep = c("-" * 64, "cyan")
    box_sep = c("╔" + c("═" * 62, "bright_cyan"), "bright_cyan") + c("╗\n", "bright_cyan")
    box_bot = c("╚" + c("═" * 62, "bright_cyan"), "bright_cyan" + "_" + c("╝", "bright_cyan"))
    mid_sep = c("╠" + c("═" * 62, "bright_cyan"), "bright_cyan") + c("╣\n", "bright_cyan")
    profit_color = "bright_green" if state.profit >= 0 else "bright_red"
    gain_color = "bright_green"
    loss_color_val = "bright_red"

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
