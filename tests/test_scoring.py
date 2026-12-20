from stock_picks.scoring import fill_next_day, hit_rate_line, hit_rates, is_hit


def rows():
    return [
        {"date": "2026-12-17", "ticker": "AAA", "signal": "BUY", "next_day_change_pct": "1.00"},
        {"date": "2026-12-18", "ticker": "AAA", "signal": "BUY", "next_day_change_pct": ""},
        {"date": "2026-12-18", "ticker": "BBB", "signal": "SELL", "next_day_change_pct": ""},
        {"date": "2026-12-18", "ticker": "CCC", "signal": "HOLD", "next_day_change_pct": ""},
    ]


def test_fill_next_day_only_fills_previous_session():
    r = rows()
    n = fill_next_day(r, "2026-12-21", {"AAA": -0.5, "BBB": -2.0, "CCC": 0.4})
    assert n == 3
    assert r[0]["next_day_change_pct"] == "1.00"
    assert [x["next_day_change_pct"] for x in r[1:]] == ["-0.50", "-2.00", "0.40"]


def test_fill_next_day_with_no_earlier_session():
    r = [{"date": "2026-12-18", "ticker": "AAA", "signal": "BUY", "next_day_change_pct": ""}]
    assert fill_next_day(r, "2026-12-18", {"AAA": 1.0}) == 0


def test_is_hit():
    assert is_hit("BUY", 0.1) and not is_hit("BUY", -0.1)
    assert is_hit("SELL", -0.1) and not is_hit("SELL", 0.1)
    assert is_hit("HOLD", 0.9) and not is_hit("HOLD", 1.5)


def test_hit_rates_and_line():
    r = rows()
    fill_next_day(r, "2026-12-21", {"AAA": -0.5, "BBB": -2.0, "CCC": 0.4})
    rates = hit_rates(r)
    assert rates["ALL"] == {"hits": 3, "scored": 4}
    assert rates["BUY"] == {"hits": 1, "scored": 2}
    assert hit_rate_line(rates).startswith("Hit rate: overall 3/4 (75%)")


def test_hit_rate_line_when_empty():
    assert hit_rate_line(hit_rates([])) == "Hit rate: nothing scored yet."
