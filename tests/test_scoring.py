from stock_picks.scoring import README_END, README_START, replace_readme_block, scorecard_table, buy_sell_scorecard, fill_next_day, hit_rate_line, hit_rates, is_hit, scorecard_line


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


def test_buy_sell_scorecard():
    r = [
        {"date": "2026-12-17", "ticker": "AAA", "signal": "BUY", "next_day_change_pct": "2.00"},
        {"date": "2026-12-17", "ticker": "BBB", "signal": "SELL", "next_day_change_pct": "2.00"},
        {"date": "2026-12-17", "ticker": "CCC", "signal": "HOLD", "next_day_change_pct": "5.00"},
        {"date": "2026-12-18", "ticker": "AAA", "signal": "BUY", "next_day_change_pct": "1.00"},
        {"date": "2026-12-18", "ticker": "BBB", "signal": "SELL", "next_day_change_pct": "-3.00"},
        {"date": "2026-12-21", "ticker": "AAA", "signal": "BUY", "next_day_change_pct": ""},
    ]
    c = buy_sell_scorecard(r)
    assert c["last_date"] == "2026-12-18" and (c["last_hits"], c["last_count"]) == (2, 2)
    assert abs(c["last_net_pct"] - 2.0) < 1e-9          # (+1 + 3) / 2
    assert (c["all_hits"], c["all_count"], c["sessions"]) == (3, 4, 2)
    assert abs(c["all_net_pct"] - 2.0) < 1e-9           # day 1 nets 0%, day 2 nets +2%
    line = scorecard_line(c)
    assert "2/2 right (100%), net profit +2.00%" in line and "3/4 right (75%)" in line


def test_scorecard_when_empty():
    assert scorecard_line(buy_sell_scorecard([])) == "Buy/Sell scorecard: nothing scored yet."


def test_readme_block_replaced():
    readme = "# Title\n\n" + README_START + "\nold\n" + README_END + "\n\nRest.\n"
    c = buy_sell_scorecard([{"date": "2026-12-18", "ticker": "A", "signal": "BUY", "next_day_change_pct": "1.00"}])
    out = replace_readme_block(readme, scorecard_table({"US": c, "India": {}}, "2026-12-23 07:47 IST"))
    assert "old" not in out and out.startswith("# Title") and out.endswith("Rest.\n")
    assert "| US | 2026-12-18 | 1/1 (100%) | +1.00% |" in out
    assert "| India | nothing scored yet |" in out
    assert replace_readme_block("no markers", "x") == "no markers"
