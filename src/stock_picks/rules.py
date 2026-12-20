"""The fixed Buy / Sell / Hold rules. Same rules every day, so the hit rate means something."""

from dataclasses import dataclass, field
from typing import List, Optional

UP, DOWN, MIXED, NA = "Up", "Down", "Mixed", "n/a"
BUY, SELL, HOLD = "BUY", "SELL", "HOLD"
HIGH, MEDIUM, LOW = "High", "Medium", "Low"

RSI_BUY_MAX = 70.0        # BUY only if RSI is at or below this
RSI_SELL_MIN = 30.0       # a downtrend SELL needs RSI above this (not already oversold)
RSI_STRETCHED = 75.0      # "stretched" SELL: RSI above this ...
STRETCH_PCT = 15.0        # ... and the close more than this % above the 50-day average
EARNINGS_WAIT_DAYS = 2    # HOLD if earnings are due within this many trading days


@dataclass
class TickerData:
    ticker: str
    close: float
    day_change_pct: Optional[float] = None
    sma50: Optional[float] = None
    sma200: Optional[float] = None
    rsi14: Optional[float] = None
    ipo_price: Optional[float] = None
    earnings_in_trading_days: Optional[int] = None
    major_negative_news: bool = False
    news_cuts_other_way: bool = False


@dataclass
class Decision:
    ticker: str
    trend: str
    signal: str
    confidence: str
    reasons: List[str] = field(default_factory=list)


def trend(d: TickerData) -> str:
    """Up if the close is above both averages, Down if below both, Mixed otherwise.

    Young listings with no 200-day average use the 50-day average, plus the IPO
    price when it is known. With no averages at all, the trend is n/a.
    """
    if d.sma50 is None and d.sma200 is None:
        return NA
    if d.sma200 is None:
        refs = [d.sma50] + ([d.ipo_price] if d.ipo_price is not None else [])
    elif d.sma50 is None:
        refs = [d.sma200]
    else:
        refs = [d.sma50, d.sma200]
    if all(d.close > r for r in refs):
        return UP
    if all(d.close < r for r in refs):
        return DOWN
    return MIXED


def decide(d: TickerData) -> Decision:
    t = trend(d)
    reasons: List[str] = []
    rsi = d.rsi14

    if d.major_negative_news:
        signal = SELL
        reasons.append("major negative news")
    elif t == DOWN and rsi is not None and rsi > RSI_SELL_MIN:
        signal = SELL
        reasons.append(f"below its averages, RSI {rsi:.1f} above {RSI_SELL_MIN:.0f}")
    elif (
        rsi is not None
        and d.sma50 is not None
        and rsi > RSI_STRETCHED
        and d.close > d.sma50 * (1 + STRETCH_PCT / 100)
    ):
        signal = SELL
        reasons.append(f"stretched: RSI {rsi:.1f} and more than {STRETCH_PCT:.0f}% above the 50-day average")
    elif d.earnings_in_trading_days is not None and d.earnings_in_trading_days <= EARNINGS_WAIT_DAYS:
        signal = HOLD
        reasons.append(f"earnings due within {EARNINGS_WAIT_DAYS} trading days")
    elif t == UP and rsi is not None and rsi <= RSI_BUY_MAX:
        signal = BUY
        reasons.append(f"above its averages, RSI {rsi:.1f} at or below {RSI_BUY_MAX:.0f}")
    else:
        signal = HOLD
        if t == NA:
            reasons.append("no moving average yet, so no trend rule can fire")
        elif rsi is None:
            reasons.append("RSI is n/a")
        elif t == MIXED:
            reasons.append("trend is mixed")
        elif t == UP:
            reasons.append(f"uptrend but RSI {rsi:.1f} is above {RSI_BUY_MAX:.0f}")
        else:
            reasons.append(f"downtrend but RSI {rsi:.1f} is already oversold")

    return Decision(d.ticker, t, signal, confidence(d, t, signal), reasons)


def confidence(d: TickerData, t: str, signal: str) -> str:
    """Low if a key number is missing or the news cuts the other way.
    High if trend, RSI and news all point the same way. Medium otherwise."""
    missing_key = d.rsi14 is None or d.sma50 is None or d.sma200 is None
    if missing_key or d.news_cuts_other_way:
        return LOW
    rsi = d.rsi14
    if signal == BUY and t == UP and 50 <= rsi <= RSI_BUY_MAX:
        return HIGH
    if signal == SELL and (d.major_negative_news or (t == DOWN and rsi < 50)):
        return HIGH
    return MEDIUM
