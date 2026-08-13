import numpy as np
from typing import List, Tuple, Dict, Optional


def compute_equity_curve(timestamps: List, balances: List[float]) -> Dict:
    """
    Given a list of (timestamp, balance) tuples, compute the running equity curve.
    Returns a dict with arrays of: timestamps, equities, peaks, drawdowns_usd, drawdown_pcts, returns.
    """
    if not balances or len(balances) < 2:
        return {
            'timestamps': timestamps or [],
            'equities': np.array(balances or []),
            'peaks': np.array(balances or []),
            'drawdowns_usd': np.array([0.0] * (len(balances) or 1)),
            'drawdown_pcts': np.array([0.0] * (len(balances) or 1)),
            'returns': np.array([]),
        }

    equities = np.array(balances, dtype=float)
    n = len(equities)

    # Running peak (maximum so far)
    peaks = np.maximum.accumulate(equities)

    # Drawdowns (absolute and percentage)
    drawdowns_usd = peaks - equities
    drawdown_pcts = np.where(peaks > 0, drawdowns_usd / peaks * 100, 0.0)

    # Per-bar returns
    returns = np.diff(equities) / np.where(equities[:-1] > 0, equities[:-1], 1e-10)

    return {
        'timestamps': timestamps or [i for i in range(n)],
        'equities': equities,
        'peaks': peaks,
        'drawdowns_usd': drawdowns_usd,
        'drawdown_pcts': drawdown_pcts,
        'returns': returns,
    }


def compute_drawdown_metrics(
    equity_data: Dict,
    timeframe: str = "15m",
    risk_free_rate: float = 0.0,
) -> Dict:
    """
    Given equity curve data dict, compute all drawdown and risk metrics.
    Returns a dict with:
      max_dd_usd, max_dd_pct, max_dd_duration_bars, calmar_ratio,
      sortino_ratio, sharpe_ratio, var_95, var_99, ulcer_index,
      num_bars, start_balance, end_balance, annualized_return
    """
    equities = equity_data['equities']
    returns = equity_data['returns']
    n = len(equities)

    # Guard: single bar or no data
    if n < 2 or len(returns) == 0:
        return {
            'max_dd_usd': 0.0,
            'max_dd_pct': 0.0,
            'max_dd_duration_bars': 0,
            'calmar_ratio': 0.0,
            'sortino_ratio': 0.0,
            'sharpe_ratio': 0.0,
            'var_95': 0.0,
            'var_99': 0.0,
            'ulcer_index': 0.0,
            'num_bars': n,
            'start_balance': float(equities[0]) if n > 0 else 0.0,
            'end_balance': float(equities[-1]) if n > 0 else 0.0,
            'annualized_return': 0.0,
        }

    peaks = equity_data['peaks']
    drawdowns_usd = equity_data['drawdowns_usd']
    drawdown_pcts = equity_data['drawdown_pcts']

    # 1. Max Drawdown ($)
    max_dd_usd = float(np.max(drawdowns_usd))

    # 2. Max Drawdown (%)
    max_dd_pct = float(np.max(drawdown_pcts))

    # 3. Max Drawdown Duration (bars from peak to recovery)
    max_dd_duration = _compute_max_drawdown_duration(equities, peaks)

    # 4. Calmar Ratio = annualized_return / max_dd_pct
    annualized_return = _compute_annualized_return(returns, n, timeframe)
    if max_dd_pct > 0:
        calmar_ratio = annualized_return / max_dd_pct
    else:
        calmar_ratio = 999.0 if annualized_return > 0 else 0.0
    calmar_ratio = min(calmar_ratio, 999.0)

    # 5. Sortino Ratio
    sortino_ratio = _compute_sortino(returns, risk_free_rate)

    # 6. Sharpe Ratio
    sharpe_ratio = _compute_sharpe(returns, risk_free_rate)

    # 7. VaR (95%) — 5th percentile of per-bar returns
    var_95 = float(np.percentile(returns, 5)) if len(returns) > 0 else 0.0

    # 8. VaR (99%) — 1st percentile of per-bar returns
    var_99 = float(np.percentile(returns, 1)) if len(returns) > 0 else 0.0

    # 9. Ulcer Index = sqrt(mean(drawdown_pct^2))
    ulcer_index = float(np.sqrt(np.mean(drawdown_pcts ** 2)))

    start_balance = float(equities[0])
    end_balance = float(equities[-1])

    return {
        'max_dd_usd': round(max_dd_usd, 2),
        'max_dd_pct': round(max_dd_pct, 4),
        'max_dd_duration_bars': int(max_dd_duration),
        'calmar_ratio': round(calmar_ratio, 4),
        'sortino_ratio': round(sortino_ratio, 4),
        'sharpe_ratio': round(sharpe_ratio, 4),
        'var_95': round(var_95, 4),
        'var_99': round(var_99, 4),
        'ulcer_index': round(ulcer_index, 4),
        'num_bars': n,
        'start_balance': start_balance,
        'end_balance': end_balance,
        'annualized_return': round(annualized_return, 4),
    }


def _compute_max_drawdown_duration(equities: np.ndarray, peaks: np.ndarray) -> int:
    """Compute max drawdown duration in bars (peak to recovery or end of period)."""
    max_duration = 0
    in_drawdown = False
    peak_bar = 0

    for i in range(len(equities)):
        if equities[i] == peaks[i] and i > 0 and equities[i - 1] < peaks[i]:
            # Hit a new peak after being in drawdown
            if in_drawdown:
                duration = i - peak_bar
                if duration > max_duration:
                    max_duration = duration
                in_drawdown = False
        elif equities[i] < peaks[i]:
            if not in_drawdown:
                in_drawdown = True
                peak_bar = i

    # Check if still in drawdown at end
    if in_drawdown:
        duration = len(equities) - 1 - peak_bar
        if duration > max_duration:
            max_duration = duration

    return max_duration


def _compute_annualized_return(returns: np.ndarray, n_bars: int, timeframe: str) -> float:
    """Annualize the total return based on bar count and timeframe."""
    # Bars per year by timeframe
    bars_per_year = _get_bars_per_year(timeframe)
    if bars_per_year <= 0 or n_bars <= 1:
        return 0.0

    # Total return
    total_return = (returns.sum()) / max(abs(returns.mean()) * n_bars, 1e-10) if n_bars > 0 else 0.0

    # Simpler: use cumulative growth rate
    # Annualized = (1 + total_return) ^ (bars_per_year / n_bars) - 1
    # But for simplicity, use mean return annualized
    mean_return = float(np.mean(returns))
    annualized = mean_return * bars_per_year

    return annualized


def _get_bars_per_year(timeframe: str) -> float:
    """Estimate bars per year for a given timeframe string."""
    tf_map = {
        "1m": 252 * 240,       # 1 min: 240 bars/hour * 24 * 365 (crypto) or ~390 (stocks)
        "5m": 252 * 48,        # 5 min
        "15m": 252 * 16,       # 15 min: 16 bars/hour * 6.5 hours * 252 trading days
        "30m": 252 * 8,        # 30 min
        "1h": 252 * 6,         # 1 hour
        "1h30m": 252 * 4,
        "4h": 252 * 1.5,       # 4 hours
        "1d": 252,             # 1 day
        "1w": 52,              # 1 week
        "1M": 12,              # 1 month
    }
    return tf_map.get(timeframe, 252 * 16)  # default to 15m


def _compute_sharpe(returns: np.ndarray, risk_free_rate: float) -> float:
    """Compute annualized Sharpe ratio."""
    if len(returns) < 2:
        return 0.0
    mean_ret = float(np.mean(returns))
    std_ret = float(np.std(returns, ddof=1))
    if std_ret == 0:
        return 0.0
    # Annualize (assuming returns are per-bar)
    bars_per_year = _get_bars_per_year("15m")
    annualized_mean = mean_ret * bars_per_year
    annualized_std = std_ret * np.sqrt(bars_per_year)
    return (annualized_mean - risk_free_rate) / annualized_std


def _compute_sortino(returns: np.ndarray, risk_free_rate: float) -> float:
    """Compute annualized Sortino ratio."""
    if len(returns) < 2:
        return 0.0
    mean_ret = float(np.mean(returns))
    # Downside deviation: only negative returns
    negative_returns = returns[returns < 0]
    if len(negative_returns) == 0:
        return 0.0
    downside_dev = float(np.sqrt(np.mean(negative_returns ** 2)))
    if downside_dev == 0:
        return 0.0
    bars_per_year = _get_bars_per_year("15m")
    annualized_mean = mean_ret * bars_per_year
    annualized_downside = downside_dev * np.sqrt(bars_per_year)
    return (annualized_mean - risk_free_rate) / annualized_downside
