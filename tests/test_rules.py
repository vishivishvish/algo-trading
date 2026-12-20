import pytest

from stock_picks.rules import BUY, DOWN, HIGH, HOLD, LOW, MEDIUM, MIXED, NA, SELL, UP, TickerData, decide, trend

# Numbers from the first report, US session of 2026-12-18.
DEC18 = [
    ("NVDA", 141.22, 174.14, 198.93, 46.08, SELL),
    ("TSM", 355.06, 383.40, 401.85, 49.39, SELL),
    ("GOOGL", 282.49, 297.49, 334.19, 49.41, SELL),
    ("META", 712.46, 649.70, 628.06, 64.84, BUY),
    ("AAPL", 337.76, 345.49, 310.65, 45.36, HOLD),
    ("DELL", 354.25, 385.56, 367.58, 51.89, SELL),
]


@pytest.mark.parametrize("ticker,close,s50,s200,rsi,expected", DEC18)
def test_dec18_signals_match_first_report(ticker, close, s50, s200, rsi, expected):
    d = decide(TickerData(ticker, close, sma50=s50, sma200=s200, rsi14=rsi))
    assert d.signal == expected


def test_young_listing_without_any_average_holds():
    d = decide(TickerData("ANT", 155.07, rsi14=77.68))
    assert d.trend == NA
    assert d.signal == HOLD
    assert d.confidence == LOW


def test_young_listing_uses_50_day_and_ipo_price():
    d = TickerData("SPCX", 154.0, sma50=150.0, rsi14=62.69, ipo_price=135.0)
    assert trend(d) == UP
    assert decide(d).signal == BUY
    assert trend(TickerData("SPCX", 140.0, sma50=150.0, ipo_price=135.0)) == MIXED


def test_trend_down_and_mixed():
    assert trend(TickerData("X", 90, sma50=100, sma200=110)) == DOWN
    assert trend(TickerData("X", 105, sma50=100, sma200=110)) == MIXED


def test_stretched_sell():
    d = decide(TickerData("X", 120, sma50=100, sma200=90, rsi14=80))
    assert d.signal == SELL


def test_uptrend_but_overbought_not_stretched_holds():
    d = decide(TickerData("X", 110, sma50=100, sma200=90, rsi14=78))
    assert d.signal == HOLD


def test_major_negative_news_forces_sell():
    d = decide(TickerData("X", 120, sma50=100, sma200=90, rsi14=60, major_negative_news=True))
    assert d.signal == SELL
    assert d.confidence == HIGH


def test_earnings_soon_holds_unless_sell():
    up = TickerData("X", 120, sma50=100, sma200=90, rsi14=60, earnings_in_trading_days=1)
    assert decide(up).signal == HOLD
    down = TickerData("X", 80, sma50=100, sma200=90, rsi14=45, earnings_in_trading_days=1)
    assert decide(down).signal == SELL


def test_oversold_downtrend_holds():
    d = decide(TickerData("X", 80, sma50=100, sma200=90, rsi14=25))
    assert d.signal == HOLD


def test_confidence_levels():
    assert decide(TickerData("X", 120, sma50=100, sma200=90, rsi14=60)).confidence == HIGH
    assert decide(TickerData("X", 120, sma50=100, sma200=90, rsi14=45)).confidence == MEDIUM
    assert decide(TickerData("X", 120, sma50=100, sma200=90, rsi14=60, news_cuts_other_way=True)).confidence == LOW
