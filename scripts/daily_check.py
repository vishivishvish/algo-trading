"""Run the daily Stock Picks check on one snapshot file.

Usage:
    python scripts/daily_check.py --snapshot data/snapshots/2026-12-21.json --run-time "2026-12-22 07:47 IST"
    python scripts/daily_check.py --market india --snapshot data/india-snapshots/2026-12-21.json --run-time "2026-12-22 07:47 IST"

It reads the snapshot (the day's numbers, gathered by the scheduled task),
applies the fixed rules, scores the previous session's picks, and writes:
    <reports dir>/YYYY-MM-DD.md   the day's report
    <reports dir>/picks-log.csv   one row per ticker per day
    <reports dir>/run-log.md      the chat message, newest first
The reports dir is reports/stock-picks for the US (the default) and reports/india-picks for India.
Then it prints the chat message.
"""

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from stock_picks import indicators, report, scoring  # noqa: E402
from stock_picks.markets import MARKETS, US, Market  # noqa: E402
from stock_picks.rules import TickerData, decide  # noqa: E402

REPORTS = ROOT / "reports" / "stock-picks"
NUMERIC = ("close", "day_change_pct", "sma50", "sma200", "rsi14", "ipo_price")


def load_config(path: Path):
    """Returns (tickers, names, notes, not_listed).

    "tickers" may be a list of symbols, or a mapping of symbol to company name
    (e.g. GROWW: Groww). Names, when given, are shown next to each symbol."""
    cfg = yaml.safe_load(path.read_text()) or {}
    raw = cfg.get("tickers", []) or []
    if isinstance(raw, dict):
        tickers, names = list(raw), {t: n for t, n in raw.items() if n}
    else:
        tickers, names = list(raw), {}
    notes = dict(cfg.get("notes", {}) or {})
    # "dividend_frequency" maps a symbol to how often it pays a dividend (monthly or quarterly);
    # each gets a flag on its line.
    for t, freq in (cfg.get("dividend_frequency", {}) or {}).items():
        flag = f"Pays a {freq} dividend."
        notes[t] = (notes[t] + " " if t in notes else "") + flag
    return tickers, names, notes, cfg.get("not_listed", {}) or {}


def fill_from_closes(info: dict) -> None:
    """If the snapshot has a close history, compute the averages and RSI from it."""
    closes = info.get("closes")
    if not closes:
        return
    for key, value in (
        ("sma50", indicators.sma(closes, 50)),
        ("sma200", indicators.sma(closes, 200)),
        ("rsi14", indicators.rsi(closes, 14)),
    ):
        if value is not None:
            info[key] = round(value, 2)


def to_ticker_data(ticker: str, info: dict) -> TickerData:
    for key in NUMERIC:
        if info.get(key) is not None:
            info[key] = float(info[key])
    return TickerData(
        ticker=ticker,
        close=info["close"],
        day_change_pct=info.get("day_change_pct"),
        sma50=info.get("sma50"),
        sma200=info.get("sma200"),
        rsi14=info.get("rsi14"),
        ipo_price=info.get("ipo_price"),
        earnings_in_trading_days=info.get("earnings_in_trading_days"),
        major_negative_news=bool(info.get("major_negative_news", False)),
        news_cuts_other_way=bool(info.get("news_cuts_other_way", False)),
    )


def run(snapshot_path: Path, run_time: str, write: bool = True, root: Path = ROOT, market: Market = US) -> str:
    reports = root / market.reports_dir
    tickers, names, notes, not_listed = load_config(root / market.config)
    snapshot = json.loads(snapshot_path.read_text())
    snapshot.setdefault("gaps", [])

    decisions = []
    for t in tickers:
        info = snapshot["tickers"].get(t)
        if not info or info.get("close") is None:
            snapshot["gaps"].append(f"{t} has no close in the snapshot, so it was skipped")
            snapshot["tickers"].pop(t, None)
            continue
        fill_from_closes(info)
        decisions.append(decide(to_ticker_data(t, info)))

    log_path = reports / "picks-log.csv"
    rows = scoring.read_log(log_path)
    day_changes = {
        d.ticker: snapshot["tickers"][d.ticker]["day_change_pct"]
        for d in decisions
        if snapshot["tickers"][d.ticker].get("day_change_pct") is not None
    }
    scoring.fill_next_day(rows, snapshot["session_date"], day_changes)
    rates_line = (scoring.scorecard_line(scoring.buy_sell_scorecard(rows)) + "\n"
                  + scoring.hit_rate_line(scoring.hit_rates(rows)))

    rows = [r for r in rows if r["date"] != snapshot["session_date"]]
    rows += report.csv_rows(snapshot, decisions, market.close_column)

    report_rel = f"{market.reports_dir}/{snapshot['session_date']}.md"
    msg = report.message(snapshot, decisions, notes, rates_line, report_rel, market, not_listed, names)

    if write:
        reports.mkdir(parents=True, exist_ok=True)
        scoring.write_log(log_path, rows, market.close_column)
        (root / report_rel).write_text(report.report_markdown(snapshot, decisions, notes, rates_line, market, not_listed, names))
        report.prepend_run_log(reports / "run-log.md", run_time, msg, market.run_log_title)
        update_readme_scorecard(root, run_time)
    return msg


def update_readme_scorecard(root: Path, run_time: str) -> None:
    """Refresh the scorecard table in README.md from every market's picks-log.csv."""
    readme = root / "README.md"
    if not readme.exists():
        return
    cards = {}
    for m in MARKETS.values():
        label = "US" if m.key == "us" else m.key.capitalize()
        cards[label] = scoring.buy_sell_scorecard(scoring.read_log(root / m.reports_dir / "picks-log.csv"))
    text = readme.read_text()
    readme.write_text(scoring.replace_readme_block(text, scoring.scorecard_table(cards, run_time)))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--market", choices=sorted(MARKETS), default="us", help="us (default) or india")
    p.add_argument("--snapshot", required=True, type=Path)
    p.add_argument("--run-time", required=True, help='India time of the run, e.g. "2026-12-22 07:47 IST"')
    p.add_argument("--dry-run", action="store_true", help="print the message without writing any files")
    a = p.parse_args()
    print(run(a.snapshot, a.run_time, write=not a.dry_run, market=MARKETS[a.market]))


if __name__ == "__main__":
    main()
