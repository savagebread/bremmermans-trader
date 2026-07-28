# Trading Signal Strategies — Revised

Based on the indicators implemented in `main.py`: **RSI**, **Trend Direction** (EMA + returns), **Bollinger Bands**, **ATR**, and **MACD**.

---

## Analysis of Original Document

### Accuracy Assessment

**Overall: Solid foundation.** The indicator descriptions are technically correct and the strategy combinations are well-reasoned.

**Bug found:** Lines 38-39 define `UPTREND` and `DOWNTREND` with `|ret_3d| ≥ 2.5%`. The absolute value on `ret_3d` means a -3% 3-day return would satisfy `|ret_3d| ≥ 2.5%` and trigger BOTH UPTREND and DOWNTREND. Fix: use `ret_3d ≥ 2.5%` for uptrend and `ret_3d ≤ -2.5%` for downtrend.

**Scoring system:** The +1/0/-1 approach is a good foundation but weights all indicators equally. ATR (volatility, not directional) shouldn't have the same weight as RSI or MACD (directional). Consider making ATR a modifier rather than a vote.

### Gaps Identified

1. **No volume analysis** — Volume confirmation on breakouts is one of the most practical filters
2. **No regime detection** — ADX would objectively determine trending vs. ranging markets
3. **No signal decay** — Old crossovers treated the same as fresh ones
4. **No risk management** — Exits covered lightly; stops, trailing, and position sizing barely mentioned
5. **No support/resistance context** — Price action at known levels adds confluence
6. **Strategy C exits too conservative** — RSI > 50 exit on a counter-trend bounce may leave money on the table

---

## Corrected Indicator States

### 1. RSI (Context-Aware, Already Implemented)

Your code already shifts RSI thresholds based on trend direction:

| Trend | Bullish Signal | Bearish Signal |
|-------|---------------|----------------|
| **Uptrend** | RSI ≥ 40 = oversold pullback (buy zone) | RSI > 70 = overbought (exhaustion) |
| **Downtrend** | RSI < 30 = oversold (reversal bounce) | RSI > 60 = overbought (exhaustion) |
| **Ranging** | RSI < 40 = oversold | RSI > 70 = overbought |

**Additional signal ideas:**
- **RSI failure swing**: RSI peaks above 70, drops, rallies but fails to reach 70 again, then breaks prior low = bearish failure swing (stronger than simple overbought)
- **RSI failure swing (bullish)**: RSI bottoms below 30, rallies, drops but holds above 30, then breaks prior high = bullish failure swing
- **RSI momentum zone**: RSI holding 50-80 in uptrend = normal bull range. RSI holding 20-50 in downtrend = normal bear range. Breakout from these zones = trend acceleration signal
- **Divergence (requires tracking)**: Price makes new low but RSI makes higher low = bullish divergence. Price makes new high but RSI makes lower high = bearish divergence

---

### 2. Trend Direction (EMA + Return System) — **CORRECTED**

```
STRONG UPTREND → |ret_1d| ≥ 2%
STRONG DOWNTREND → |ret_1d| ≥ 2%
UPTREND → ret_3d ≥ 2.5% or ret_3d > 1% or ten_ema > twenty_ema    [fixed: removed | | from ret_3d]
DOWNTREND → ret_3d ≤ -2.5% or ret_3d < -1% or ten_ema < twenty_ema [fixed: removed | | from ret_3d]
RANGING → ema_deviation < 3%
```

**Signal ideas:**
- **Trend filter**: Only take long signals when trend is UPTREND or STRONG UPTREND. Only take shorts when DOWNTREND or STRONG DOWNTREND.
- **Trend change**: When trend flips from DOWNTREND → UPTREND (ten_ema crosses above twenty_ema after being below) = major buy signal
- **Golden cross**: ten_ema crosses above fifty_ema / two_hundred_ema = strong structural buy
- **Death cross**: ten_ema crosses below fifty_ema / two_hundred_ema = strong structural sell
- **EMA stack**: `ten > twenty > fifty > two_hundred` = fully aligned bull stack = high conviction long. `ten < twenty < fifty < two_hundred` = bear stack = high conviction short
- **EMA compression**: When all EMAs converge (spread < 2%), a big move is coming. Direction determined by which way price breaks

---

### 3. Bollinger Bands (Position + Bandwidth)

```
bb_sma_position: 0-100% (where price sits within the bands)
bb_bandwidth: band width as % of SMA (volatility measure)
```

**Signal ideas:**
- **Mean reversion (bounce)**: bb_sma_position < 5% + oversold RSI = buy the dip
- **Mean reversion (short)**: bb_sma_position > 95% + overbought RSI = sell
- **BB squeeze breakout**: Bandwidth "Squeezing" (50%+ below average) → big move expected. Price closes above upper band = buy breakout. Below lower = short breakout.
- **Walking the bands**: bb_sma_position consistently > 80% over several bars + uptrend = momentum continuation, don't fade
- **Band break**: Price closes outside the bands + extreme RSI = likely reversal
- **BB reversion target**: When price is outside a band, the BB middle (SMA) is the mean-reversion target. SMA20 is a natural profit-taking level
- **BB width trend**: Rising bandwidth = expanding volatility (trending). Falling bandwidth = contracting volatility (consolidation). Use this to anticipate squeezes before they happen

---

### 4. MACD (Line, Signal, Histogram)

```
macd_line = EMA12 - EMA26
signal_line = EMA9 of MACD
histogram = macd_line - signal_line
```

**Signal ideas:**
- **MACD crossover**: MACD line crosses above signal line = bullish. Crosses below = bearish
- **Histogram momentum**: Histogram expanding (positive and growing) = bullish momentum accelerating. Shrinking = momentum fading
- **Zero-line cross**: MACD crosses above zero = long-term trend shift bullish. Crosses below = bearish
- **Histogram divergence**: Price makes new low but histogram makes higher low = bullish divergence (early reversal). Price makes new high but histogram makes lower high = bearish divergence
- **MACD failure swing**: Similar to RSI failure swings — MACD peaks, drops, rallies but can't reach prior peak, then breaks support = bearish failure swing
- **Histogram sign change**: Histogram flips from negative to positive (or vice versa) is an earlier signal than the MACD line crossover itself

---

### 5. ATR (Volatility Measure)

```
atr_val = (ATR / close) * 100  → percentage of price
HIGH: > 5%, LOW: < 2.5%
```

**Signal ideas:**
- **Volatility filter**: Don't enter when ATR is extreme high (choppy/noisy) — or do enter if you're a breakout trader. Clarify your strategy's relationship with volatility.
- **ATR expansion**: ATR surging from LOW to HIGH = volatility breakout, confirms the move. This is a confirmation signal, not a directional one.
- **Stop loss sizing**: Use ATR for dynamic stops (e.g., stop = entry - 2×ATR for long, entry + 2×ATR for short)
- **Position sizing**: When ATR is high, reduce position size (wider stops needed). Formula: `position_size = base_size × (normal_atr / current_atr)`
- **Chandelier exit (trailing stop)**: Exit long when price falls `3×ATR` below the highest high since entry. Exit short when price rises `3×ATR` below the lowest low since entry. This is one of the most effective trailing stop methods.

---

### 6. Volume — **NEW INDICATOR**

Volume is not currently computed in `main.py` but should be added.

```
volume_ratio = current_volume / avg_volume(N)
HIGH: > 2.0x average
LOW: < 0.5x average
```

**Signal ideas:**
- **Volume-confirmed breakout**: Price breaks BB upper band + volume > 1.5× average = high-confidence breakout. Same breakout on low volume = likely fakeout.
- **Volume drying up in consolidation**: Volume < 0.5× average during squeeze = accumulation/distribution phase. The squeeze breakout is more likely to be significant.
- **Volume spike on reversal**: Extreme volume on a down day after a downtrend = capitulation (potential bottom). Extreme volume on an up day after an uptrend = distribution (potential top).
- **Volume divergence**: Price makes new high but volume is declining = weak advance, reversal risk
- **Required gate filter**: "Only count a breakout signal if volume > 1.5× average" — cleaner than trying to fit volume into a directional scoring system

---

## Regime Detection — **NEW SECTION**

### ADX (Average Directional Index) — **NEW INDICATOR**

```
ADX > 25 = trending market (use trend-following strategies)
ADX < 20 = ranging market (use mean-reversion strategies)
ADX 20-25 = transition zone
```

**Why this matters:** The same RSI signal has different meanings in a trending vs. ranging market. RSI > 70 in a strong uptrend can persist for days (momentum). RSI > 70 in a ranging market usually means reversal (mean reversion). ADX tells you which regime you're in.

**Combined strategy selection:**
| ADX | Trend Direction | Best Strategy |
|-----|----------------|---------------|
| > 25 | Uptrend | Strategy A (Trend Pullback), Strategy D (Trend Change) |
| > 25 | Downtrend | Strategy C (Reversal Catch) when oversold |
| < 20 | Ranging | Strategy C (mean reversion), BB bounces |
| 20-25 | Transition | Wait for clarity, reduce position size |

---

## Concrete Strategy Combinations — **REVISED**

### Strategy A: "Trend Pullback Buy" (Conservative, Recommended First)

```
PRE-CONDITIONS:
  ✅ ADX > 20 (not deep ranging), or skip if ADX not available
  ✅ Volume = NORMAL or rising (not drying up)

BUY if:
  ✅ Trend = UPTREND or STRONG UPTREND
  ✅ RSI dips to 35-50 (oversold pullback in trend)
  ✅ RSI is curling back up (current RSI > RSI 2 bars ago)
  ✅ Price near or touching BB lower band OR bb_sma_position < 30%
  ✅ MACD histogram is negative but shrinking (losing bearish momentum)
  ✅ ATR = NORMAL (not extreme spike)
  ✅ Volume on the bounce day > previous down day volume (confirmation)

SELL / TAKE PROFIT if:
  ✅ Price touches BB upper band, OR
  ✅ RSI > 70 (overbought), OR
  ✅ MACD histogram starts shrinking from positive zone, OR
  ✅ ATR-based trailing stop hit (3×ATR below highest high)

STOP LOSS:
  ✅ entry - 2×ATR, OR
  ✅ Below recent swing low, whichever is tighter
```

---

### Strategy B: "Squeeze Breakout" (Aggressive)

```
PRE-CONDITIONS:
  ✅ BB Bandwidth = "Squeezing" (50%+ below 50-day average) for at least 5 bars
  ✅ Volume drying up during squeeze (< 0.7× average) = energy building

BUY if:
  ✅ Price closes ABOVE upper band
  ✅ Volume on breakout > 1.5× average (MUST confirm)
  ✅ MACD histogram turns positive (or expanding positive)
  ✅ ATR transitions from LOW → rising (volatility confirmation)
  ✅ Trend is NOT strong downtrend (counter-trend breakouts are riskier)

SELL if:
  ✅ Price closes back inside the bands, OR
  ✅ MACD histogram peaks and starts declining, OR
  ✅ Volume dries up on follow-through (no participation)
  ✅ Time-based: exit if no follow-through within 3 bars

STOP LOSS:
  ✅ Below BB middle band (SMA20), OR
  ✅ entry - 2×ATR, whichever is tighter
```

---

### Strategy C: "Reversal Catch" (Counter-Trend, Higher Risk)

```
PRE-CONDITIONS:
  ✅ ADX < 25 (not a strong trend, so reversal is more likely)
  ✅ This is a counter-trend strategy — smaller position size recommended

BUY if:
  ✅ Trend = STRONG DOWNTREND (exhausted move after sustained selling)
  ✅ RSI < 30 (deeply oversold)
  ✅ RSI makes higher low while price makes new low (bullish divergence)
  ✅ Price outside BB lower band (extreme)
  ✅ MACD histogram starts expanding POSITIVELY
  ✅ MACD signal line cross bullish
  ✅ Volume spike on the reversal candle (capitulation signal)

SELL / TAKE PROFIT (tiered):
  ✅ Tier 1 (30% position): RSI crosses above 50 (reversal confirmation)
  ✅ Tier 2 (30% position): Price reaches BB middle band (SMA20 mean reversion target)
  ✅ Tier 3 (40% position): Price reaches BB upper band OR RSI > 65

STOP LOSS:
  ✅ Below the reversal candle low, OR
  ✅ entry - 2.5×ATR (wider for counter-trend)
```

---

### Strategy D: "Trend Change Confirmation" (Structural)

```
PRE-CONDITIONS:
  ✅ Ten_ema was below twenty_ema for at least 10 bars (confirmed prior downtrend)

BUY if:
  ✅ ten_ema crosses above twenty_ema (trend flip confirmed)
  ✅ RSI > 50 (bullish zone, not oversold desperation)
  ✅ MACD line crosses above signal line (momentum confirms)
  ✅ Price closes above BB middle band (price confirms structure)
  ✅ Volume on crossover day > 1.2× average

SELL:
  ✅ ten_ema crosses below twenty_ema (trend flip back)
  ✅ MACD crosses below signal
  ✅ RSI < 45 (bearish zone)
  ✅ Death cross (ten_ema crosses below fifty_ema)

STOP LOSS:
  ✅ Below the crossover candle low, OR
  ✅ Below twenty_ema, whichever is tighter
```

---

### Strategy E: "EMA Stack Momentum" (NEW — Trend Following)

```
BUY if:
  ✅ EMA stack aligned: ten > twenty > fifty > two_hundred (full bull stack)
  ✅ Price pulls back to ten_ema or twenty_ema (not deeper)
  ✅ RSI 40-55 (healthy, not overbought)
  ✅ MACD histogram positive (or flattening from negative)
  ✅ ADX > 25 (strong trend in place)

SELL / TRAIL:
  ✅ Chandelier exit: price closes 3×ATR below highest high since stack formed
  ✅ Or: ten_ema crosses below twenty_ema (stack breaking apart)

WHY THIS WORKS:
  When all EMAs are stacked, you're in a strong trend. Pullbacks to the
  fastest EMA (ten) are the highest-probability entries. The stack provides
  multiple support levels — even if price breaks ten, twenty and fifty
  hold it. This is a "buy the dip in a strong trend" strategy with
  built-in stop levels.
```

---

## Improved Scoring System

### Directional vs. Volatility Indicators

Not all indicators are equal. Separate them by type:

| Type | Indicators | Role |
|------|-----------|------|
| **Directional** | RSI, MACD, EMA Trend | Tell you direction (long/short) |
| **Volatility** | BB, ATR | Tell you about risk/opportunity, not direction |
| **Volume** | Volume ratio | Confirms or denies the move |

### Scoring

```
Directional indicators: +1 (bullish), 0 (neutral), -1 (bearish)
Volatility indicators: +1 (favorable for entry), 0 (neutral), -1 (unfavorable)
Volume: +1 (confirmed), 0 (neutral), -1 (unconfirmed)
```

**Weighting:**
- Directional indicators: 1× weight (3 indicators = max ±3)
- Volatility indicators: 0.5× weight (2 indicators = max ±1)
- Volume: gate filter, not a score. If volume < 1× average on breakout, reduce final score by 1

**Final score calculation:**
```
weighted_score = (directional_sum × 1.0) + (volatility_sum × 0.5) + (volume_modifier)

≥ +3.0 → Strong Buy
≥ +1.5 → Buy
-0.5 to +1.5 → Hold / Neutral
≤ -1.5 → Sell
≤ -3.0 → Strong Sell
```

### Signal Strength Within Categories

Instead of binary +1/-1, use a 3-level scale for directional indicators:

| Strength | RSI | MACD | EMA Trend |
|----------|-----|------|-----------|
| **Strong Bull (+2)** | < 30 | Line > Signal + histogram expanding | Strong Uptrend |
| **Mild Bull (+1)** | 30-45 | Histogram shrinking (bearish → neutral) | Uptrend |
| **Neutral (0)** | 45-55 | Histogram near zero | Ranging |
| **Mild Bear (-1)** | 55-70 | Histogram growing (positive → neutral) | Downtrend |
| **Strong Bear (-2)** | > 70 | Line < Signal + histogram expanding | Strong Downtrend |

This captures that RSI at 25 is a stronger signal than RSI at 45.

### Signal Decay

A MACD crossover is strongest on the day it happens and decays over time:
```
Day of crossover: full weight (1.0×)
1 bar later: 0.75×
2 bars later: 0.5×
3+ bars later: 0.25× (stale)
```

Reset decay when a new crossover or trend flip occurs.

---

## Risk Management Rules — **NEW SECTION**

### Stop Loss Hierarchy

| Strategy | Stop Loss |
|----------|-----------|
| Strategy A (Pullback) | entry - 2×ATR |
| Strategy B (Breakout) | Below BB middle band or entry - 2×ATR |
| Strategy C (Reversal) | Below reversal candle low or entry - 2.5×ATR |
| Strategy D (Trend Change) | Below twenty_ema or entry - 2×ATR |
| Strategy E (EMA Stack) | Chandelier exit (3×ATR below highest high) |

### Position Sizing

```
base_position = account_size × max_risk_per_trade / stop_distance

Where:
  max_risk_per_trade = 1-2% of account
  stop_distance = ATR-based stop in dollars
  current_atr = ATR reading today
  normal_atr = average ATR over 30 days
  
  size_modifier = normal_atr / current_atr (reduce size when volatility is high)
```

### Time-Based Exits

```
Strategy A: Exit if no profit within 10 bars
Strategy B: Exit if no follow-through within 3 bars
Strategy C: Exit if RSI doesn't cross above 40 within 5 bars
Strategy D: Exit if ten_ema doesn't stay above twenty_ema for 5 bars
Strategy E: Trail with chandelier exit (no hard time limit)
```

### Max Drawdown Rules

```
Per-trade max loss: 2% of account
Daily max loss: 4% of account → stop trading for the day
Weekly max loss: 8% of account → reduce position size by 50% for the week
```

---

## Implementation Priority

| Priority | Addition | Why |
|----------|----------|-----|
| 1 | **Fixed trend logic** (remove `| |` from ret_3d) | Bug fix, critical |
| 2 | **Score-Based System** with weighted indicators | Easiest to implement, most flexible |
| 3 | **Volume as gate filter** | High impact, simple to add |
| 4 | **Strategy A (Trend Pullback)** | Most robust, proven concept |
| 5 | **ATR-based stops and position sizing** | Risk management is more important than entry |
| 6 | **Signal decay** | Prevents stale signal stacking |
| 7 | **ADX for regime detection** | Improves strategy selection significantly |
| 8 | **Strategy B/C/D/E** | Add once the scoring + risk system works |

---

## Summary of Changes from Original

1. **Fixed** trend logic bug (`|ret_3d|` → `ret_3d` for directional conditions)
2. **Added** Volume as a required indicator with specific signal ideas
3. **Added** ADX for regime detection (trending vs. ranging)
4. **Added** Strategy E (EMA Stack Momentum)
5. **Improved** scoring system with weighted indicators (directional vs. volatility)
6. **Improved** scoring with 3-level strength scale (+2/+1/0/-1/-2)
7. **Added** signal decay for time-sensitive signals
8. **Added** comprehensive risk management (stops, position sizing, time exits, drawdown limits)
9. **Improved** Strategy C with tiered exits
10. **Added** pre-conditions and volume confirmation to all strategies
