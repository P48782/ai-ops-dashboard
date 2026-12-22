# AI-Augmented Operations Dashboard

A live full-funnel marketing dashboard: impressions, visits, leads,
conversions and revenue by channel. It turns the numbers into plain-English
takeaways, and an optional AI analyst (Anthropic Claude API) writes briefings
and reports from whatever is on screen.

**Live demo:** https://priyanka-ai-ops.streamlit.app

**All data is synthetic.** Impressions and leads are simulated from sessions
using assumed click-through and lead rates (see `extend_funnel_data.py`).

**Stack:** Python · Streamlit · Pandas · Plotly · Anthropic Claude API

## What it shows

- **Funnel:** revenue, spend, return on ad spend, cost per conversion, the
  conversion rate between stages, and which channels carry each stage.
- **Channels:** paid channel efficiency and a full table, with CSV download.
- **Trends:** any metric by day with a 7-day average.
- **Customer health:** open support tickets and satisfaction.
- **AI analyst:** briefings, channel comparison, unusual days, full report, or
  your own question. Needs an API key; the rest works without one.

ROAS and cost per conversion count paid channels only, so free channels do not
make the advertising look better than it is.

## Project structure

```
app.py                    # Streamlit app (filters, charts, tabs)
data_utils.py             # Loading, aggregation, rule-based takeaways
ai_engine.py              # Claude API calls and prompts
ops_marketing_data.csv    # Synthetic data (90 days, 5 channels)
extend_funnel_data.py     # How impressions and leads were simulated
.streamlit/config.toml    # Theme
```

## Setup

1. **Install dependencies** (Python 3.10+ recommended):

   ```bash
   pip install -r requirements.txt
   ```

2. **Set your Anthropic API key.** Either:

   - Copy `env.example` to `.env` and fill in `ANTHROPIC_API_KEY`, or
   - Paste the key into the AI analyst tab. It stays in your browser session
     and is not shared with other visitors.

   Get a key from the [Anthropic Console](https://console.anthropic.com).

3. **Run it:**

   ```bash
   streamlit run app.py
   ```

   The app opens at `http://localhost:8501`.

## Using your own data

Swap out `ops_marketing_data.csv` or point `data_utils.load_data()`
at a different source (a warehouse query, an internal API, a Google Sheet).
Everything downstream expects a DataFrame with these columns:

| column                    | meaning                              |
|----------------------------|---------------------------------------|
| `date`                    | ISO date, one row per (date, channel) |
| `channel`                 | marketing/traffic channel name        |
| `impressions`             | times the channel was seen            |
| `sessions`                | site/app sessions (visits)            |
| `leads`                   | visitors who left their details       |
| `spend`                   | marketing spend for that channel/day  |
| `conversions`             | conversions attributed to the channel |
| `revenue`                 | revenue attributed to the channel     |
| `conv_rate_pct`           | conversions / sessions × 100          |
| `support_ticket_backlog`  | open support tickets that day         |
| `csat_score`              | customer satisfaction score (0–100)   |

If your schema differs, adjust the `groupby`/aggregation logic in
`data_utils.py` accordingly — the AI prompts in `ai_engine.py` just consume
whatever columns are in the DataFrames they're given, so they don't need
changes unless you rename columns.

## Notes on the AI layer

- Prompts in `ai_engine.py` only ever see **pre-aggregated** metrics (daily
  rollups and channel summaries), not raw event-level or PII data — keep it
  that way if you connect a real backend.
- The model is configurable via the `ANTHROPIC_MODEL` env var
  (defaults to `claude-sonnet-5`). Use a smaller/faster model if you want
  cheaper, snappier interactive responses, or a larger one for the full
  report draft.
- Each AI action is a separate, on-demand API call (not run automatically on
  every filter change) to keep token usage predictable.

## Extending this further

- Swap the CSV for a live connector (warehouse, CRM, ad platforms) in
  `data_utils.load_data()`.
- Add scheduled runs (e.g. via `cron` + a headless script that calls
  `ai_engine.generate_full_report()` and emails/Slacks the output) for
  automated recurring reporting.
- Add authentication (e.g. `streamlit-authenticator`) before deploying
  anywhere outside a trusted internal network.
