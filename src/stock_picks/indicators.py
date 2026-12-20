"""Price indicators computed from a list of daily closes (oldest first).

These are only used when a snapshot includes a ticker's close history.
Otherwise the snapshot's own sma50, sma200 and rsi14 numbers are used.
"""

from typing import Optional, Sequence


def sma(closes: Sequence[float], window: int) -> Optional[float]:
    """Simple moving average of the last `window` closes, or None if there are too few."""
    if window <= 0:
        raise ValueError("window must be positive")
    if len(closes) < window:
        return None
    recent = closes[-window:]
    return sum(recent) / window


def rsi(closes: Sequence[float], period: int = 14) -> Optional[float]:
    """Relative Strength Index, using Wilder's smoothing (Wilder, 1978).

    1. Work out each day's change from the day before.
    2. The first average gain and loss are plain averages over the first `period` changes.
    3. After that, each new average is (previous average * (period - 1) + today's value) / period.
    4. RS = average gain / average loss, and RSI = 100 - 100 / (1 + RS).

    Returns None if there are fewer than period + 1 closes.
    """
    if period <= 0:
        raise ValueError("period must be positive")
    if len(closes) < period + 1:
        return None

    changes = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [max(c, 0.0) for c in changes]
    losses = [max(-c, 0.0) for c in changes]

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for g, l in zip(gains[period:], losses[period:]):
        avg_gain = (avg_gain * (period - 1) + g) / period
        avg_loss = (avg_loss * (period - 1) + l) / period

    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)
