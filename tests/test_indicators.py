import pytest

from stock_picks.indicators import rsi, sma


def test_sma_uses_last_window():
    assert sma([1, 2, 3, 4, 5], 2) == 4.5


def test_sma_too_few_closes():
    assert sma([1, 2], 3) is None


def test_rsi_all_gains_is_100():
    assert rsi(list(range(1, 20))) == 100.0


def test_rsi_all_losses_is_0():
    assert rsi(list(range(20, 1, -1))) == pytest.approx(0.0)


def test_rsi_equal_gains_and_losses_is_50():
    closes = [10, 11] * 10
    # Over any even number of changes, gains and losses match.
    assert rsi(closes[:15], period=14) == pytest.approx(50.0)


def test_rsi_flat_is_50():
    assert rsi([5.0] * 20) == 50.0


def test_rsi_wilder_smoothing_by_hand():
    # period 2: changes +2, -1, +1
    # first averages over +2, -1: gain 1.0, loss 0.5
    # then +1: gain (1.0*1 + 1)/2 = 1.0, loss (0.5*1 + 0)/2 = 0.25
    # RS = 4, RSI = 100 - 100/5 = 80
    assert rsi([10, 12, 11, 12], period=2) == pytest.approx(80.0)


def test_rsi_too_few_closes():
    assert rsi([1, 2, 3], period=14) is None
