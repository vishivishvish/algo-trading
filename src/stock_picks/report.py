"""Turns one day's snapshot and decisions into the report, the CSV rows, the run log and the chat message."""

from pathlib import Path
from typing import Dict, List

from stock_picks.markets import US, Market
from stock_picks.rules import Decision, NA

DISCLAIMER = "Rules-based signals for research, not financial advice."


def _money(x, cur: str = "$") -> str:
    return "n/a" if x is None else f"{cur}{x:,.2f}"


def _pct(x) -> str:
    return "n/a" if x is None else f"{x:+.2f}%"


def _num(x) -> str:
    return "n/a" if x is None else f"{x:.2f}"


def reason_line(d: Decision, info: Dict) -> str:
    text = "; ".join(d.reasons)
    note = info.get("reason_note")
    return f"{text}; {note}" if note else text


def _label(ticker: str, names: Dict[str, str]) -> str:
    name = (names or {}).get(ticker)
    return f"{ticker} ({name})" if name else ticker


def message(snapshot: Dict, decisions: List[Decision], notes: Dict[str, str], rates_line: str, report_path: str,
            market: Market = US, not_listed: Dict[str, str] = None, names: Dict[str, str] = None) -> str:
    cur = market.currency
    lines = [f"{market.session_label} of {snapshot['session_date']} (signals for {snapshot.get('next_session_date', 'the next session')})."]
    if snapshot.get("market_note"):
        lines[0] += " " + snapshot["market_note"]
    lines.append("")
    for d in decisions:
        info = snapshot["tickers"][d.ticker]
        line = (
            f"- {_label(d.ticker, names)}: {d.signal} ({d.confidence}), close {_money(info.get('close'), cur)} "
            f"({_pct(info.get('day_change_pct'))}), {reason_line(d, info)}."
        )
        if d.ticker in notes:
            line += " " + notes[d.ticker]
        lines.append(line)
    for name, why in (not_listed or {}).items():
        lines.append(f"- {name}: no signal, {why}.")
    lines.append("")
    lines.append(rates_line + f" Report: {report_path}.")
    gaps = snapshot.get("gaps") or []
    if gaps:
        lines.append("Gaps: " + "; ".join(gaps) + ".")
    lines.append("")
    lines.append(DISCLAIMER)
    return "\n".join(lines)


def report_markdown(snapshot: Dict, decisions: List[Decision], notes: Dict[str, str], rates_line: str,
                    market: Market = US, not_listed: Dict[str, str] = None, names: Dict[str, str] = None) -> str:
    cur = market.currency
    title = "Stock Picks" if market is US else "India Picks"
    out = [f"# {title}: {market.session_label} of {snapshot['session_date']}", ""]
    out.append(
        f"Signals for the next {market.session_label} ({snapshot.get('next_session_date', 'n/a')}), "
        "from the fixed rules in `src/stock_picks/rules.py`."
    )
    if snapshot.get("market_note"):
        out += ["", snapshot["market_note"]]
    out += ["", "| Ticker | Close | Day % | 50-day | 200-day | Trend | RSI | Signal | Confidence | Reason |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for d in decisions:
        i = snapshot["tickers"][d.ticker]
        trend = d.trend if d.trend != NA else "n/a (too new)"
        out.append(
            f"| {_label(d.ticker, names)} | {_money(i.get('close'), cur)} | {_pct(i.get('day_change_pct'))} | {_money(i.get('sma50'), cur)} | "
            f"{_money(i.get('sma200'), cur)} | {trend} | {_num(i.get('rsi14'))} | {d.signal} | {d.confidence} | {reason_line(d, i)} |"
        )
    if notes:
        out += [""] + [f"- {t}: {n}" for t, n in notes.items() if t in snapshot["tickers"]]
    if not_listed:
        out += [""] + [f"- {t}: no signal, {why}." for t, why in not_listed.items()]

    out += ["", "## Earnings and 52-week range", ""]
    for d in decisions:
        i = snapshot["tickers"][d.ticker]
        out.append(
            f"- {d.ticker}: next earnings {i.get('next_earnings') or 'n/a'}; "
            f"52-week range {_money(i.get('low_52w'), cur)} to {_money(i.get('high_52w'), cur)}."
        )

    news = [(d.ticker, n) for d in decisions for n in snapshot["tickers"][d.ticker].get("news", [])]
    out += ["", "## News that mattered", ""]
    out += [f"- {t}: {n}" for t, n in news] if news else ["- None recorded."]

    out += ["", "## Running hit rate", "", rates_line]

    gaps = snapshot.get("gaps") or []
    if gaps:
        out += ["", "## Gaps", ""] + [f"- {g}" for g in gaps]

    out += ["", "## Sources", "", "| Ticker | Item | URL | Page shows it? |", "|---|---|---|---|"]
    for d in decisions:
        for s in snapshot["tickers"][d.ticker].get("sources", []):
            out.append(f"| {d.ticker} | {s.get('item', '')} | {s.get('url', '')} | {s.get('verified', 'n/a')} |")
    out += ["", DISCLAIMER, ""]
    return "\n".join(out)


def csv_rows(snapshot: Dict, decisions: List[Decision], close_column: str = "close_usd") -> List[Dict[str, str]]:
    rows = []
    for d in decisions:
        i = snapshot["tickers"][d.ticker]
        close = i.get("close")

        def above(avg):
            if avg is None:
                return "n/a"
            return "yes" if close > avg else "no"

        rows.append({
            "date": snapshot["session_date"],
            "ticker": d.ticker,
            close_column: f"{close:.2f}",
            "day_change_pct": "" if i.get("day_change_pct") is None else f"{i['day_change_pct']:.2f}",
            "above_50dma": above(i.get("sma50")),
            "above_200dma": above(i.get("sma200")),
            "rsi14": "n/a" if i.get("rsi14") is None else f"{i['rsi14']:.2f}",
            "signal": d.signal,
            "confidence": d.confidence,
            "next_day_change_pct": "",
        })
    return rows


def prepend_run_log(path: Path, run_time: str, text: str, title: str = "Stock Picks run log") -> None:
    header = f"# {title}\n\nEvery run's message to Vish, newest first.\n"
    body = path.read_text() if path.exists() else header
    if not body.startswith(f"# {title}"):
        body = header + "\n" + body
    head, _, rest = body.partition("\n## ")
    entry = f"\n## Run of {run_time}\n\n{text}\n"
    new = head.rstrip("\n") + "\n" + entry + ("\n## " + rest if rest else "")
    path.write_text(new)
