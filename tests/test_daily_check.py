import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("daily_check", ROOT / "scripts" / "daily_check.py")
daily_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(daily_check)


def setup(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "stock_picks.yaml").write_text(
        "tickers:\n  - AAA\n  - BBB\nnotes:\n  BBB: Read this one with care.\n"
    )
    reports = tmp_path / "reports" / "stock-picks"
    reports.mkdir(parents=True)
    (reports / "picks-log.csv").write_text(
        "date,ticker,close_usd,day_change_pct,above_50dma,above_200dma,rsi14,signal,confidence,next_day_change_pct\n"
        "2026-12-18,AAA,100.00,1.00,yes,yes,60.00,BUY,High,\n"
    )
    (reports / "run-log.md").write_text(
        "# Stock Picks run log\n\nEvery run's message to Vish, newest first.\n\n## Run of 2026-12-21 03:15 IST\n\nOld message.\n"
    )
    snap = tmp_path / "snap.json"
    snap.write_text(json.dumps({
        "session_date": "2026-12-21",
        "next_session_date": "2026-12-22",
        "tickers": {
            "AAA": {"close": 102.0, "day_change_pct": 2.0, "sma50": 95, "sma200": 90, "rsi14": 60,
                    "sources": [{"item": "close", "url": "https://example.com/aaa", "verified": "YES"}]},
            "BBB": {"close": 50.0, "day_change_pct": -1.0, "closes": [float(x) for x in range(1, 16)]},
        },
    }))
    return snap


def test_end_to_end(tmp_path):
    snap = setup(tmp_path)
    msg = daily_check.run(snap, "2026-12-22 07:47 IST", root=tmp_path)
    reports = tmp_path / "reports" / "stock-picks"

    assert "- AAA: BUY (High), close $102.00 (+2.00%)" in msg
    assert "Read this one with care." in msg
    assert "Hit rate: overall 1/1 (100%), BUY 1/1 (100%)." in msg
    assert msg.endswith("Rules-based signals for research, not financial advice.")

    log = (reports / "picks-log.csv").read_text().splitlines()
    assert log[1].endswith(",BUY,High,2.00")
    assert len(log) == 4

    run_log = (reports / "run-log.md").read_text()
    assert run_log.index("## Run of 2026-12-22 07:47 IST") < run_log.index("## Run of 2026-12-21 03:15 IST")
    assert (reports / "2026-12-21.md").exists()


def test_rerun_same_day_does_not_duplicate_rows(tmp_path):
    snap = setup(tmp_path)
    daily_check.run(snap, "2026-12-22 07:47 IST", root=tmp_path)
    daily_check.run(snap, "2026-12-22 08:00 IST", root=tmp_path)
    log = (tmp_path / "reports" / "stock-picks" / "picks-log.csv").read_text().splitlines()
    assert len(log) == 4


def test_missing_ticker_is_a_gap(tmp_path):
    snap = setup(tmp_path)
    data = json.loads(snap.read_text())
    del data["tickers"]["BBB"]
    snap.write_text(json.dumps(data))
    msg = daily_check.run(snap, "2026-12-22 07:47 IST", write=False, root=tmp_path)
    assert "BBB has no close in the snapshot" in msg


def test_india_market_uses_its_own_files_and_rupees(tmp_path):
    from stock_picks.markets import INDIA

    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "india_picks.yaml").write_text(
        "tickers:\n  HDFCBANK: HDFC Bank\nnot_listed:\n  Zepto: not listed yet\n"
    )
    snap = tmp_path / "snap.json"
    snap.write_text(json.dumps({
        "session_date": "2026-12-21",
        "next_session_date": "2026-12-22",
        "tickers": {"HDFCBANK": {"close": 1000.0, "day_change_pct": 0.5, "sma50": 950, "sma200": 900, "rsi14": 60}},
    }))
    msg = daily_check.run(snap, "2026-12-22 07:47 IST", root=tmp_path, market=INDIA)
    reports = tmp_path / "reports" / "india-picks"

    assert msg.startswith("NSE session of 2026-12-21")
    assert "- HDFCBANK (HDFC Bank): BUY (High), close \u20b91,000.00 (+0.50%)" in msg
    assert "- Zepto: no signal, not listed yet." in msg
    assert (reports / "picks-log.csv").read_text().startswith("date,ticker,close_inr,")
    assert (reports / "run-log.md").read_text().startswith("# India Picks run log")
    assert (reports / "2026-12-21.md").exists()
    assert not (tmp_path / "reports" / "stock-picks").exists()


def test_dividend_flag(tmp_path):
    cfg = tmp_path / "picks.yaml"
    cfg.write_text("tickers:\n  AAA: Alpha\n  BBB: Beta\nnotes:\n  BBB: Read this one with care.\n"
                   "dividend_frequency:\n  AAA: monthly\n  BBB: quarterly\n")
    _, _, notes, _ = daily_check.load_config(cfg)
    assert notes["AAA"] == "Pays a monthly dividend."
    assert notes["BBB"] == "Read this one with care. Pays a quarterly dividend."
