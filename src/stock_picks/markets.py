"""The markets the daily check covers. Same rules for each; only labels, files and currency differ."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Market:
    key: str
    session_label: str      # e.g. "US session", used in the message and report
    currency: str           # symbol put in front of prices
    config: str             # watchlist file, relative to the repo root
    reports_dir: str        # reports, picks-log.csv and run-log.md, relative to the repo root
    snapshots_dir: str      # where the task saves each session's inputs
    close_column: str       # name of the close column in picks-log.csv
    run_log_title: str


US = Market(
    key="us",
    session_label="US session",
    currency="$",
    config="config/stock_picks.yaml",
    reports_dir="reports/stock-picks",
    snapshots_dir="data/snapshots",
    close_column="close_usd",
    run_log_title="Stock Picks run log",
)

INDIA = Market(
    key="india",
    session_label="NSE session",
    currency="\u20b9",
    config="config/india_picks.yaml",
    reports_dir="reports/india-picks",
    snapshots_dir="data/india-snapshots",
    close_column="close_inr",
    run_log_title="India Picks run log",
)

MARKETS = {m.key: m for m in (US, INDIA)}
