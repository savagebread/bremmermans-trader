# Trading Signal Strategies

Based on the indicators implemented in `main.py`: **RSI**, **Trend Direction** (EMA + returns), **Bollinger Bands**, **ATR**, and **MACD**.

---

## Current State

The `analyze_indicators` function computes detailed states for all five indicators, but **it always returns `"No"`** — the actual buy/sell decision logic hasn't been wired up yet.

---

## Signal Ideas by Indicator

### 1. RSI (Context-Aware, Already Implemented)

Your code already shifts RSI thresholds based on trend direction:

| Trend | Bullish Signal | Bearish Signal |
|-------|---------------|----------------|
| **Uptrend** | RSI ≥ 40 = oversold pullback (buy zone) | RSI > 70 = overbought (exhaustion) |
| **Downtrend** | RSI < 30 = oversold (reversal bounce) | RSI > 60 = overbought (exhaustion) |
| **Ranging** | RSI < 40 = oversold | RSI > 70 = overbought |

**Signal ideas:**
- **Pullback entry**: In an uptrend, buy when RSI dips to 35-50 and starts curling back up
- **Momentum continuation**: In an uptrend, RSI > 55 and rising = add to position
- **Reversal**: RSI < 30 in downtrend + MACD histogram starts expanding bullish = long reversal
- **RSI divergence** (requires comparing price vs RSI over N bars — not currently computed)

---

### 2. Trend Direction (EMA + Return System)

```
STRONG UPTREND → |ret_1d| ≥ 2%
STRONG DOWNTREND → |ret_1d| ≥ 2%
UPTREND → |ret_3d| ≥ 2.5% or ret_3d > 1% or ten_ema > twenty_ema
DOWNTREND → |ret_3d| ≥ 2.5% or ret_3d < -1% or ten_ema < twenty_ema
RANGING → ema_deviation < 3%
```

**Signal ideas:**
- **Trend filter**: Only take long signals when trend is UPTREND or STRONG UPTREND
- **Trend change**: When trend flips from DOWNTREND → UPTREND (ten_ema crosses above twenty_ema after being below) = major buy signal
- **Golden cross**: ten_ema crosses above fifty_ema / two_hundred_ema = strong structural buy
- **EMA stack**: `ten > twenty > fifty > two_hundred` = fully aligned bull stack = high conviction long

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
- **Zero-line cross**: MACD crosses above zero = long-term trend shift bullish
- **Histogram divergence**: Price makes new low but histogram makes higher low = bullish divergence (early reversal)

---

### 5. ATR (Volatility Measure)

```
atr_val = (ATR / close) * 100  → percentage of price
HIGH: > 5%, LOW: < 2.5%
```

**Signal ideas:**
- **Volatility filter**: Don't enter when ATR is extreme high (choppy/noisy)
- **ATR expansion**: ATR surging from LOW to HIGH = volatility breakout, confirms the move
- **Stop loss sizing**: Use ATR for dynamic stops (e.g., stop = entry - 2×ATR)
- **Position sizing**: When ATR is high, reduce position size (wider stops needed)

---

## Concrete Strategy Combinations

### Strategy A: "Trend Pullback Buy" (Conservative)

```
BUY if:
  ✅ Trend = UPTREND or STRONG UPTREND
  ✅ RSI dips to 35-50 (oversold pullback in trend)
  ✅ Price near or touching BB lower band
  ✅ MACD histogram is negative but starting to flatten/shrink
  ✅ ATR = NORMAL (not extreme)

SELL/TAKE PROFIT if:
  ✅ Price touches BB upper band, OR
  ✅ RSI > 70 (overbought), OR
  ✅ MACD histogram starts shrinking from positive zone
```

---

### Strategy B: "Squeeze Breakout" (Aggressive)

```
BUY if:
  ✅ BB Bandwidth = "Squeezing" (50%+ below avg)
  ✅ Price closes ABOVE upper band
  ✅ MACD histogram turns positive (or expanding positive)
  ✅ ATR transitions from LOW → rising (volatility confirmation)

SELL if:
  ✅ Price closes back inside the bands, OR
  ✅ MACD histogram peaks and starts declining
```

---

### Strategy C: "Reversal Catch" (Counter-Trend)

```
BUY if:
  ✅ Trend = STRONG DOWNTREND (exhausted move)
  ✅ RSI < 30 (deeply oversold)
  ✅ Price outside BB lower band (extreme)
  ✅ MACD histogram starts expanding POSITIVELY
  ✅ MACD signal line cross bullish

SELL if:
  ✅ RSI crosses above 50 (reversal complete)
  ✅ Price reaches BB middle band (mean reversion target)
```

---

### Strategy D: "Trend Change Confirmation" (Structural)

```
BUY if:
  ✅ Trend flips from DOWNTREND → UPTREND
  ✅ ten_ema crosses above twenty_ema
  ✅ RSI > 50 (bullish zone)
  ✅ MACD line crosses above signal line
  ✅ Price above BB middle band

SELL if:
  ✅ ten_ema crosses below twenty_ema
  ✅ MACD crosses below signal
  ✅ RSI < 45 (bearish zone)
```

---

## Implementation Suggestions

### 1. Score-Based Approach

Instead of a single boolean, score each indicator:
- **+1** = bullish signal
- **0** = neutral
- **-1** = bearish signal

Sum all scores:
- **≥ +4** = Strong Buy
- **≥ +2** = Buy
- **-1 to +1** = Hold / Neutral
- **≤ -2** = Sell
- **≤ -4** = Strong Sell

This is more nuanced and lets you tune the weighting of each indicator.

### 2. State Tracking

Store the previous day's indicator states to detect:
- **Crossovers** (MACD line crossing signal line)
- **Trend flips** (trend changing direction)
- **Momentum shifts** (histogram direction changes)

### 3. Histogram Divergence Detection

Track price highs/lows and histogram highs/lows separately. If they diverge, that's a powerful early reversal signal.

### 4. Timeframe Awareness

Your code already adapts periods per timeframe (1-min vs 1-day). Strategy thresholds should also scale accordingly — a 2% 1-day move means something different than a 2% 1-hour move.

---

## Recommended Order of Implementation

| Priority | Strategy | Why |
|----------|----------|-----|
| 1 | **Score-Based System** | Easiest to implement, most flexible, no hardcoding |
| 2 | **Strategy A (Trend Pullback)** | Most robust, proven concept |
| 3 | **State Tracking** | Needed for crossover/divergence detection |
| 4 | **Strategy B/C/D** | Add once the scoring system works |
