"""Scores past signals against what the stock did on the next trading day."""

import csv
from pathlib import Path
from typing import Dict, List

FIELDS = [
    "date", "ticker", "close_usd", "day_change_pct", "above_50dma", "above_200dma",
    "rsi14", "signal", "confidence", "next_day_change_pct",
]
HOLD_BAND_PCT = 1.0  # a HOLD is a hit if the next day moved within this many % either way


def read_log(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def fields_for(close_column: str = "close_usd") -> List[str]:
    return [close_column if f == "close_usd" else f for f in FIELDS]


def write_log(path: Path, rows: List[Dict[str, str]], close_column: str = "close_usd") -> None:
    fields = fields_for(close_column)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def fill_next_day(rows: List[Dict[str, str]], session_date: str, day_changes: Dict[str, float]) -> int:
    """For rows from earlier sessions with no next-day result yet, fill in today's move.
    Only the most recent earlier session is filled, since today is its next trading day.
    Returns how many rows were filled."""
    earlier = sorted({r["date"] for r in rows if r["date"] < session_date})
    if not earlier:
        return 0
    prev = earlier[-1]
    filled = 0
    for r in rows:
        if r["date"] == prev and not r.get("next_day_change_pct") and r["ticker"] in day_changes:
            r["next_day_change_pct"] = f"{day_changes[r['ticker']]:.2f}"
            filled += 1
    return filled


def is_hit(signal: str, move: float) -> bool:
    if signal == "BUY":
        return move > 0
    if signal == "SELL":
        return move < 0
    return abs(move) <= HOLD_BAND_PCT


def hit_rates(rows: List[Dict[str, str]]) -> Dict[str, Dict[str, int]]:
    """Counts of hits and scored picks, overall and per signal type."""
    out = {k: {"hits": 0, "scored": 0} for k in ("ALL", "BUY", "SELL", "HOLD")}
    for r in rows:
        move = r.get("next_day_change_pct")
        if not move:
            continue
        hit = is_hit(r["signal"], float(move))
        for key in ("ALL", r["signal"]):
            if key in out:
                out[key]["scored"] += 1
                out[key]["hits"] += int(hit)
    return out


def hit_rate_line(rates: Dict[str, Dict[str, int]]) -> str:
    if rates["ALL"]["scored"] == 0:
        return "Hit rate: nothing scored yet."
    parts = []
    for key in ("ALL", "BUY", "SELL", "HOLD"):
        s = rates[key]
        if s["scored"]:
            label = "overall" if key == "ALL" else key
            parts.append(f"{label} {s['hits']}/{s['scored']} ({100 * s['hits'] / s['scored']:.0f}%)")
    return "Hit rate: " + ", ".join(parts) + "."
