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


def signed_return(signal: str, move: float) -> float:
    """Next-day profit in % of a one-day position: long for a BUY, short for a SELL."""
    return move if signal == "BUY" else -move


def buy_sell_scorecard(rows: List[Dict[str, str]]) -> Dict:
    """Success rate and net profit of the BUY and SELL picks: for the most recent scored session
    and cumulatively since the first logged session.

    Net profit assumes an equal amount in every BUY (held long) and SELL (held short) for one day,
    before costs. A session's net is the average of its picks' returns; the cumulative net compounds
    those session nets."""
    by_date: Dict[str, List[float]] = {}
    hits_by_date: Dict[str, int] = {}
    for r in rows:
        move = r.get("next_day_change_pct")
        if r.get("signal") not in ("BUY", "SELL") or not move:
            continue
        m = float(move)
        by_date.setdefault(r["date"], []).append(signed_return(r["signal"], m))
        hits_by_date[r["date"]] = hits_by_date.get(r["date"], 0) + int(is_hit(r["signal"], m))
    if not by_date:
        return {}
    dates = sorted(by_date)
    last = dates[-1]
    growth = 1.0
    for d in dates:
        growth *= 1 + sum(by_date[d]) / len(by_date[d]) / 100
    return {
        "last_date": last,
        "last_hits": hits_by_date[last],
        "last_count": len(by_date[last]),
        "last_net_pct": sum(by_date[last]) / len(by_date[last]),
        "first_date": dates[0],
        "sessions": len(dates),
        "all_hits": sum(hits_by_date.values()),
        "all_count": sum(len(v) for v in by_date.values()),
        "all_net_pct": (growth - 1) * 100,
    }


def scorecard_line(card: Dict) -> str:
    if not card:
        return "Buy/Sell scorecard: nothing scored yet."
    def pct(x):
        return f"{x:+.2f}%"
    return (
        f"Buy/Sell scorecard: picks of {card['last_date']}: {card['last_hits']}/{card['last_count']} right "
        f"({100 * card['last_hits'] / card['last_count']:.0f}%), net profit {pct(card['last_net_pct'])}. "
        f"Since {card['first_date']} ({card['sessions']} session{'s' if card['sessions'] != 1 else ''}): {card['all_hits']}/{card['all_count']} right "
        f"({100 * card['all_hits'] / card['all_count']:.0f}%), net profit {pct(card['all_net_pct'])} compounded. "
        "(Equal amount in each pick, BUY held long and SELL held short for one day, before costs.)"
    )


README_START = "<!-- scorecard:start -->"
README_END = "<!-- scorecard:end -->"


def scorecard_table(cards: Dict[str, Dict], updated: str) -> str:
    """Markdown table of the Buy/Sell scorecard per market, for the README."""
    lines = [
        README_START,
        f"_Updated automatically by each daily run. Last update: {updated}._",
        "",
        "| Market | Last scored picks | Success (last) | Net profit (last) | Since | Sessions | Success (cumulative) | Net profit (cumulative) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for label, c in cards.items():
        if not c:
            lines.append(f"| {label} | nothing scored yet | | | | | | |")
            continue
        lines.append(
            f"| {label} | {c['last_date']} | {c['last_hits']}/{c['last_count']} ({100 * c['last_hits'] / c['last_count']:.0f}%) "
            f"| {c['last_net_pct']:+.2f}% | {c['first_date']} | {c['sessions']} "
            f"| {c['all_hits']}/{c['all_count']} ({100 * c['all_hits'] / c['all_count']:.0f}%) | {c['all_net_pct']:+.2f}% |"
        )
    lines += ["", "Only BUY and SELL picks count. Net profit assumes an equal amount in each pick, BUY held long and SELL held short "
              "for one day, before costs; the cumulative figure compounds the daily nets.", README_END]
    return "\n".join(lines)


def replace_readme_block(readme: str, block: str) -> str:
    """Swap the text between the scorecard markers (markers included) for block. Unchanged if the markers are missing."""
    i, j = readme.find(README_START), readme.find(README_END)
    if i == -1 or j == -1 or j < i:
        return readme
    return readme[:i] + block + readme[j + len(README_END):]
