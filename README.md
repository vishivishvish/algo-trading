# algo-trading

A daily Buy / Sell / Hold check on two small watchlists, one of US stocks and one of Indian (NSE) stocks. Every signal comes from the same fixed rules, every pick is logged, and every pick is scored against what the stock did the next day, so we can see whether the rules actually work.

These are rules-based signals for research, not financial advice. Nothing here places orders.

## Scorecard

<!-- scorecard:start -->
_Updated automatically by each daily run. Last update: 2026-12-28 10:42 IST._

| Market | Last scored picks | Success (last) | Net profit (last) | Since | Sessions | Success (cumulative) | Net profit (cumulative) |
|---|---|---|---|---|---|---|---|
| US | 2026-12-21 | 23/52 (44%) | -0.36% | 2026-12-18 | 2 | 56/132 (42%) | -0.63% |
| India | 2026-12-22 | 3/4 (75%) | +0.03% | 2026-12-21 | 2 | 4/9 (44%) | -0.52% |

Only BUY and SELL picks count. Net profit assumes an equal amount in each pick, BUY held long and SELL held short for one day, before costs; the cumulative figure compounds the daily nets.
<!-- scorecard:end -->

## The watchlist

US: edit [`config/stock_picks.yaml`](config/stock_picks.yaml). It holds about 136 stocks, ADRs, and ETFs, from NVDA to CRWD (CrowdStrike, added on 2026-12-28).

India: edit [`config/india_picks.yaml`](config/india_picks.yaml) (NSE symbols, prices in rupees). It holds 20 stocks: GROWW, PWL (PhysicsWallah), INDIGO, HDFCBANK, SWIGGY, ETERNAL (Zomato), KALYANKJIL (Kalyan Jewellers), ICICIBANK, LTF (L&T Finance), HYUNDAI, TMPV and TMCV (the two Tata Motors listings after the 2025 demerger), UNIONBANK, SBIN, CANBK, HAL, MAZDOCK, COCHINSHIP, CIPLA and ASIANPAINT. Zepto is under `not_listed`: it gets a line in the message but no signal until it lists.

Both files have a `dividend_frequency` list of the symbols that pay a regular dividend (monthly, quarterly, twice-yearly or yearly); each gets "Pays a quarterly dividend." (or the matching frequency) on its line. As of Dec 2026 that is 79 of the US names and 15 of the 20 India names.

Each file maps every symbol to its company name (for example `GROWW: Groww`), and the name is shown next to the symbol in messages and reports. Both lists use exactly the same rules. Each market keeps its own reports, picks log, and hit rate.

## The rules

All in [`src/stock_picks/rules.py`](src/stock_picks/rules.py):

- **Trend:** Up if the close is above both the 50-day and 200-day moving averages, Down if below both, Mixed otherwise. A young listing with no 200-day average uses the 50-day average (plus the IPO price, if known). With no averages at all, the trend is n/a.
- **SELL:** major negative news; or a Down trend with RSI(14) above 30; or RSI above 75 with the close more than 15% above its 50-day average (stretched).
- **HOLD:** earnings due within 2 trading days (unless a SELL rule fired first).
- **BUY:** an Up trend with RSI at or below 70.
- **HOLD:** everything else.
- **Confidence:** Low if a key number is missing or the news cuts the other way. High if trend, RSI and news all agree. Medium otherwise.
- **Hit rate:** a BUY is a hit if the next day closed up, a SELL if it closed down, a HOLD if the move stayed within 1% either way.
- **Buy/Sell scorecard:** every message also gives, for the BUY and SELL picks only, the success rate and the net profit of the previous session's picks, and the same two numbers since the first logged session. Net profit assumes an equal amount in each pick, BUY held long and SELL held short for one day, before costs; the cumulative figure compounds the daily nets.

RSI uses Wilder's own smoothing ([`src/stock_picks/indicators.py`](src/stock_picks/indicators.py)), from his 1978 book *New Concepts in Technical Trading Systems*.

## How the daily check runs

A scheduled Claude task, "S. SCHED - Daily Check - Stock Picks", runs Monday to Saturday at 7:47 AM IST. That is after the US session closes and before the NSE opens, so it covers the last completed session in each market. If a market had no new session since its last report (weekends, holidays, and every Monday run), it logs one line saying so. The run is unattended, so it only uses steps that need no one to approve anything.

For each market:

1. It gathers each ticker's numbers from public web sources and saves them as `data/snapshots/YYYY-MM-DD.json` for the US or `data/india-snapshots/YYYY-MM-DD.json` for India (format below), with a source URL and a YES/NO check for each number. Sources, in order:
   - **The shell, if allowed.** If stockanalysis.com, dhan.co, and trendlyne.com are in the account's allowed domains (Settings > Capabilities), it downloads the pages directly with `curl`: fast, always fresh, no limits.
   - **Otherwise, web search then fetch.** A page can only be fetched without approval if a web search returned its exact address, so it searches for each ticker's page (stockanalysis.com for the US, dhan.co, Trendlyne or INDmoney for India) and fetches what the search returns. Fetches are capped at about 35 to 40 an hour, so a full US run can take a few hours: India is finished and sent first, the US follows.
   - A page whose price is not from the session date is rejected (stored copies are common). A number that can't be found fresh is left empty and listed under "gaps"; it is never guessed. Finviz is not used, since it refuses automated fetches.
   - News is checked for every BUY and SELL and for moves over 5%.
2. It runs:

   ```bash
   pip install -r requirements.txt
   python -m pytest tests/ -q
   python scripts/daily_check.py --snapshot data/snapshots/YYYY-MM-DD.json --run-time "YYYY-MM-DD HH:MM IST"
   python scripts/daily_check.py --market india --snapshot data/india-snapshots/YYYY-MM-DD.json --run-time "YYYY-MM-DD HH:MM IST"
   ```

3. The script writes the day's report to `reports/stock-picks/YYYY-MM-DD.md` (India: `reports/india-picks/`), adds one row per ticker to that folder's `picks-log.csv`, fills in the previous session's next-day moves, puts the chat message at the top of that folder's `run-log.md`, and refreshes the Scorecard table at the top of this README. It prints the same message, which starts with the Buy/Sell scorecard.
4. The task commits and pushes, then sends the messages: the scorecard first, then a short US summary (BUY, SELL, and HOLD lists, with dividend payers marked "(div)"), then the India message.

Add `--dry-run` to print the message without writing anything.

## Snapshot format

```json
{
  "session_date": "2026-12-18",
  "next_session_date": "2026-12-21",
  "market_note": "One line on the day's market.",
  "tickers": {
    "NVDA": {
      "close": 141.22,
      "day_change_pct": 2.5,
      "sma50": 174.14,
      "sma200": 198.93,
      "rsi14": 46.08,
      "closes": [],
      "ipo_price": null,
      "low_52w": 118.25,
      "high_52w": 243.37,
      "next_earnings": null,
      "earnings_in_trading_days": null,
      "major_negative_news": false,
      "news_cuts_other_way": false,
      "reason_note": "optional extra words for the reason column",
      "news": ["One line per news item that mattered."],
      "sources": [{"item": "close, day %", "url": "https://...", "verified": "YES"}]
    }
  },
  "gaps": ["Anything that could not be found."]
}
```

India snapshots use the same format, with prices in rupees. Use `null` for any number that can't be found; never guess. If `closes` holds the daily closes (oldest first), the script works out the 50-day and 200-day averages and RSI(14) itself.

## Running tests

```bash
pip install -r requirements.txt
python -m pytest tests/ -q
```

## Project structure

```
config/stock_picks.yaml        the US watchlist, plus notes added to some tickers' lines
config/india_picks.yaml        the India (NSE) watchlist, notes, and companies not listed yet
src/stock_picks/
  indicators.py                moving averages and Wilder's RSI
  rules.py                     the fixed Buy / Sell / Hold rules and confidence
  scoring.py                   next-day results and hit rates
  report.py                    the report, CSV rows, run log and chat message
  markets.py                   per-market labels, currency and folders (US, India)
scripts/daily_check.py         runs one day's snapshot through everything and refreshes the README scorecard
data/snapshots/                one JSON file of inputs per US session
data/india-snapshots/          one JSON file of inputs per NSE session
reports/stock-picks/           US daily reports, picks-log.csv and run-log.md
reports/india-picks/           India daily reports, picks-log.csv and run-log.md
tests/                         unit tests (no network or API keys needed)
```

## History

Until Dec 2026 this repo held an intraday momentum scalper on Alpaca paper trading. It was replaced by this daily check on 2026-12-21. The old code is still in the git history.
