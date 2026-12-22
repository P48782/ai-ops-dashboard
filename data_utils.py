"""
data_utils.py
Loading, aggregation and rule-based takeaways for the dashboard.

Swap `load_data()` to pull from a real source (warehouse query, ad platform
export, Google Sheet). Everything downstream expects one row per date and
channel with these columns:

    date, channel, impressions, sessions, leads, conversions, spend, revenue,
    conv_rate_pct, support_ticket_backlog, csat_score
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

DATA_PATH = Path(__file__).parent / "ops_marketing_data.csv"

# (column, label, plain-English description), top of funnel to bottom
STAGES = [
    ("impressions", "Impressions", "Awareness: times we were seen"),
    ("sessions", "Visits", "Interest: came to the site"),
    ("leads", "Leads", "Consideration: left their details"),
    ("conversions", "Conversions", "Action: completed the goal"),
]


@st.cache_data(show_spinner=False)
def load_data(path: str | Path = DATA_PATH) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["date"])
    return df.sort_values(["date", "channel"]).reset_index(drop=True)


def filter_data(df: pd.DataFrame, start_date, end_date, channels: list[str]) -> pd.DataFrame:
    in_range = df["date"].between(pd.Timestamp(start_date), pd.Timestamp(end_date))
    return df[in_range & df["channel"].isin(channels)]


def prior_period(start_date, end_date):
    """(start, end) of the equally long period just before the selected one."""
    span = pd.Timestamp(end_date) - pd.Timestamp(start_date)
    prev_end = pd.Timestamp(start_date) - pd.Timedelta(days=1)
    return prev_end - span, prev_end


def _ratio(a, b):
    return a / b if b else None


def totals(df: pd.DataFrame) -> dict:
    """Totals plus efficiency ratios.

    ROAS and cost per conversion use paid channels only (channels with spend).
    Including free channels would credit ad money with revenue it did not buy.
    """
    t = {c: float(df[c].sum()) for c in
         ["impressions", "sessions", "leads", "conversions", "spend", "revenue"]}
    spend_by_channel = df.groupby("channel")["spend"].sum()
    paid = df[df["channel"].isin(spend_by_channel[spend_by_channel > 0].index)]
    t["roas"] = _ratio(paid["revenue"].sum(), paid["spend"].sum())
    t["cac"] = _ratio(paid["spend"].sum(), paid["conversions"].sum())
    t["backlog"] = float(df.groupby("date")["support_ticket_backlog"].sum().mean()) if len(df) else None
    t["csat"] = float(df["csat_score"].mean()) if len(df) else None
    return t


def pct_change(cur, prev):
    if cur is None or not prev:
        return None
    return (cur - prev) / prev * 100


def daily_rollup(df: pd.DataFrame) -> pd.DataFrame:
    """One row per day."""
    agg = df.groupby("date", as_index=False).agg(
        impressions=("impressions", "sum"), sessions=("sessions", "sum"),
        leads=("leads", "sum"), conversions=("conversions", "sum"),
        spend=("spend", "sum"), revenue=("revenue", "sum"),
        support_ticket_backlog=("support_ticket_backlog", "sum"),
        csat_score=("csat_score", "mean"),
    )
    agg["conv_rate_pct"] = (agg["conversions"] / agg["sessions"] * 100).round(2)
    agg["csat_score"] = agg["csat_score"].round(1)
    return agg


def channel_summary(df: pd.DataFrame) -> pd.DataFrame:
    """One row per channel. ROAS and CAC are blank where there is no ad spend."""
    agg = df.groupby("channel", as_index=False).agg(
        impressions=("impressions", "sum"), sessions=("sessions", "sum"),
        leads=("leads", "sum"), conversions=("conversions", "sum"),
        spend=("spend", "sum"), revenue=("revenue", "sum"),
    )
    spend = agg["spend"].replace(0, np.nan)
    agg["click_through_pct"] = (agg["sessions"] / agg["impressions"] * 100).round(2)
    agg["visit_to_lead_pct"] = (agg["leads"] / agg["sessions"] * 100).round(1)
    agg["lead_to_conv_pct"] = (agg["conversions"] / agg["leads"] * 100).round(1)
    agg["roas"] = (agg["revenue"] / spend).round(1)
    agg["cac"] = (spend / agg["conversions"]).round(2)
    return agg.sort_values("revenue", ascending=False).reset_index(drop=True)


def takeaways(ch: pd.DataFrame, change: dict) -> list[str]:
    """Plain-English findings worked out from the data. No AI call needed."""
    out = []

    def moved(pct):
        return "flat" if abs(pct) < 1 else f"{'up' if pct > 0 else 'down'} {abs(pct):.0f}%"

    if all(change.get(k) is not None for k in ("revenue", "sessions", "conversions")):
        spend = f", with ad spend {moved(change['spend'])}" if change.get("spend") is not None else ""
        out.append(f"**Revenue is {moved(change['revenue'])}{spend}.** Visits are "
                   f"{moved(change['sessions'])} and conversions are {moved(change['conversions'])}.")
    if len(ch) > 1:
        reach = ch.loc[ch["impressions"].idxmax()]
        reach_share = reach["impressions"] / ch["impressions"].sum() * 100
        conv_share = reach["conversions"] / ch["conversions"].sum() * 100
        if reach_share - conv_share > 10:
            out.append(f"**{reach['channel']} builds awareness, not conversions.** It drives "
                       f"{reach_share:.0f}% of impressions but {conv_share:.0f}% of conversions.")
        rev = ch.iloc[0]
        out.append(f"**{rev['channel']} brings in the most revenue:** ${rev['revenue']:,.0f}, "
                   f"{rev['revenue'] / ch['revenue'].sum() * 100:.0f}% of the total.")
    # Compare the two biggest budgets, so a tiny low-cost channel can't skew it.
    paid = ch[ch["spend"] > 0].nlargest(2, "spend").sort_values("cac")
    if len(paid) == 2:
        low, high = paid.iloc[0], paid.iloc[1]
        out.append(f"**A {high['channel']} conversion costs {high['cac'] / low['cac']:.1f}x a "
                   f"{low['channel']} one:** ${high['cac']:.2f} against ${low['cac']:.2f}.")
    return out
