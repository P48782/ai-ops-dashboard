"""
AI-Augmented Operations Dashboard
Full-funnel marketing performance: Python, Streamlit, Plotly, Claude API.

Run: streamlit run app.py
"""

from __future__ import annotations

from datetime import timedelta

import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

import ai_engine
import data_utils as du

load_dotenv()
st.set_page_config(page_title="Marketing Funnel Dashboard", page_icon=":material/filter_alt:", layout="wide")

# One fixed color per channel, so filtering never repaints the others.
COLORS = {"Paid Search": "#257de0", "Paid Social": "#f47230", "Email": "#00b894",
          "Organic": "#f2a600", "Referral": "#ee7fac"}
BLUE, INK, MUTED, GRID = "#257de0", "#191919", "#5c6470", "#e8ebef"

st.markdown("""<style>
.block-container{padding-top:2.6rem;max-width:1240px}
h1{font-size:1.9rem!important;padding-bottom:0!important}
h3{font-size:1.15rem!important;padding-top:.6rem!important}
.funnel{display:grid;grid-template-columns:repeat(4,1fr);gap:34px;margin:.3rem 0 .6rem}
.stage{position:relative;background:#f5f7fa;border-radius:10px;padding:16px 18px;color:#191919}
.stage .n{font-size:.95rem;font-weight:600}.stage .v{font-size:1.9rem;font-weight:600;line-height:1.25}
.stage .d{font-size:.82rem;color:#5c6470}
.stage .r{margin-top:10px;padding-top:9px;border-top:1px solid #dde2e8;font-size:.86rem}
.stage:not(:last-child)::after{content:"\\2192";position:absolute;right:-26px;top:38%;font-size:1.2rem;color:#5c6470}
@media(max-width:900px){.funnel{grid-template-columns:1fr;gap:26px}
.stage:not(:last-child)::after{content:"\\2193";right:50%;top:auto;bottom:-25px}}
</style>""", unsafe_allow_html=True)


def compact(v, money=False):
    if v is None:
        return "n/a"
    sign = "$" if money else ""
    for size, unit in ((1e6, "M"), (1e3, "K")):
        if abs(v) >= size:
            return f"{sign}{v / size:.1f}{unit}"
    return f"{sign}{v:,.0f}"


def md(text):
    """Escape dollar signs: Streamlit reads a pair of them as a math formula."""
    return text.replace("$", "\\$")


def style(fig, height=320, **layout):
    fig.update_layout(
        height=height, margin=dict(l=0, r=10, t=10, b=0), plot_bgcolor="white", paper_bgcolor="white",
        font=dict(size=13, color=INK), hoverlabel=dict(bgcolor="white", font_color=INK), **layout)
    fig.update_xaxes(gridcolor=GRID, zeroline=False, tickfont_color=MUTED)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont_color=MUTED)
    return fig


def show(fig, key):
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})


# ---------------------------------------------------------------- Filters
df_all = du.load_data()
min_date, max_date = df_all["date"].min().date(), df_all["date"].max().date()

st.sidebar.header("Filters")
picked = st.sidebar.date_input("Date range", value=(max_date - timedelta(days=29), max_date),
                               min_value=min_date, max_value=max_date)
if len(picked) != 2:
    st.info("Pick an end date to update the dashboard.")
    st.stop()
start, end = picked
channels = st.sidebar.pills("Channels", list(COLORS), selection_mode="multi", default=list(COLORS))
st.sidebar.divider()
st.sidebar.caption("All data here is synthetic and made for this demo. It does not come from any company.")
st.sidebar.caption("Built by Priyanka Gupta · [Code on GitHub](https://github.com/P48782/ai-ops-dashboard)")

if not channels:
    st.info("Pick at least one channel to see the dashboard.")
    st.stop()

df = du.filter_data(df_all, start, end, channels)
prev_start, prev_end = du.prior_period(start, end)
has_prior = prev_start.date() >= min_date
cur = du.totals(df)
prev = du.totals(du.filter_data(df_all, prev_start, prev_end, channels)) if has_prior else {}
daily, by_channel = du.daily_rollup(df), du.channel_summary(df)


def change(key):
    return du.pct_change(cur[key], prev.get(key))


def delta(key):
    c = change(key)
    return None if c is None else f"{c:+.1f}%"


# ---------------------------------------------------------------- Header
st.title("AI-Augmented Operations Dashboard")
compare = (f"compared with {prev_start:%b %-d} to {prev_end:%b %-d}" if has_prior
           else "no earlier period of the same length to compare with")
st.caption(f"Full-funnel marketing performance, from first impression to revenue · "
           f"{start:%b %-d} to {end:%b %-d, %Y}, {compare} · Synthetic demo data")

tab_funnel, tab_channels, tab_trends, tab_health, tab_ai = st.tabs(
    ["Funnel", "Channels", "Trends", "Customer health", "AI analyst"])

# ---------------------------------------------------------------- Funnel
with tab_funnel:
    k = st.columns(4)
    k[0].metric("Revenue", compact(cur["revenue"], True), delta("revenue"))
    k[1].metric("Ad spend", compact(cur["spend"], True), delta("spend"), delta_color="off")
    k[2].metric("Return on ad spend", f"{cur['roas']:.1f}x" if cur["roas"] else "n/a", delta("roas"),
                help="Revenue divided by spend, paid channels only.")
    k[3].metric("Cost per conversion", f"${cur['cac']:.2f}" if cur["cac"] else "n/a", delta("cac"),
                delta_color="inverse", help="Spend divided by conversions, paid channels only.")

    st.subheader("From awareness to action")
    cards = ""
    for i, (col, name, desc) in enumerate(du.STAGES):
        if i + 1 < len(du.STAGES):
            nxt, nxt_name, _ = du.STAGES[i + 1]
            rate = cur[nxt] / cur[col] * 100 if cur[col] else 0
            foot = f"<b>{rate:.1f}%</b> become {nxt_name.lower()}"
        else:
            foot = f"<b>&#36;{cur['revenue'] / cur[col]:,.0f}</b> revenue each" if cur[col] else "n/a"
        trend = f"<br>{delta(col)} vs. earlier period" if delta(col) else ""
        cards += (f'<div class="stage"><div class="n">{name}</div><div class="v">{compact(cur[col])}</div>'
                  f'<div class="d">{desc}{trend}</div><div class="r">{foot}</div></div>')
    st.markdown(f'<div class="funnel">{cards}</div>', unsafe_allow_html=True)

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Which channels carry each stage")
        rows = du.STAGES + [("revenue", "Revenue", "")]
        labels = [r[1] for r in rows]
        fig = go.Figure()
        for ch in [c for c in COLORS if c in channels]:
            r = by_channel[by_channel["channel"] == ch].iloc[0]
            share = [r[c] / cur[c] * 100 if cur[c] else 0 for c, _, _ in rows]
            fig.add_bar(y=labels, x=share, name=ch, orientation="h", width=0.62,
                        marker=dict(color=COLORS[ch], line=dict(color="white", width=2)),
                        text=[f"{s:.0f}%" if s >= 8 else "" for s in share], textposition="inside",
                        insidetextanchor="middle", textangle=0, textfont=dict(color=INK, size=12),
                        customdata=[compact(r[c], c == "revenue") for c, _, _ in rows],
                        hovertemplate=f"{ch}<br>%{{y}}: %{{customdata}} (%{{x:.1f}}%)<extra></extra>")
        style(fig, 370, barmode="stack", legend=dict(orientation="h", y=-0.12, yanchor="top", x=0, traceorder="normal"))
        fig.update_yaxes(autorange="reversed", tickfont=dict(color=INK, size=13))
        fig.update_xaxes(range=[0, 100], ticksuffix="%", showgrid=False)
        show(fig, "share")
    with right:
        st.subheader("What this says")
        points = du.takeaways(by_channel, {c: change(c) for c in ("revenue", "spend", "sessions", "conversions")})
        for p in points:
            st.markdown("- " + md(p))
        if not points:
            st.caption("Select two or more channels to compare them.")

# ---------------------------------------------------------------- Channels
with tab_channels:
    paid = by_channel[by_channel["spend"] > 0].sort_values("spend", ascending=False)
    if len(paid):
        for box, col, title, fmt in zip(
                st.columns(3, gap="large"), ["spend", "cac", "revenue"],
                ["Ad spend", "Cost per conversion", "Revenue from paid channels"],
                [lambda v: compact(v, True), lambda v: f"${v:.2f}", lambda v: compact(v, True)]):
            with box:
                st.subheader(title)
                fig = go.Figure(go.Bar(
                    y=paid["channel"], x=paid[col], orientation="h", width=0.5,
                    marker=dict(color=[COLORS[c] for c in paid["channel"]], cornerradius=4),
                    text=[fmt(v) for v in paid[col]], textposition="outside", cliponaxis=False,
                    hovertemplate="%{y}: %{text}<extra></extra>"))
                style(fig, 60 + 50 * len(paid))
                fig.update_xaxes(visible=False, range=[0, paid[col].max() * 1.3])
                fig.update_yaxes(autorange="reversed", showgrid=False, tickfont=dict(color=INK))
                show(fig, f"paid_{col}")
    st.subheader("Every channel, every stage")
    names = {"channel": "Channel", "impressions": "Impressions", "sessions": "Visits", "leads": "Leads",
             "conversions": "Conversions", "spend": "Spend", "revenue": "Revenue",
             "click_through_pct": "Impr. to visit", "visit_to_lead_pct": "Visit to lead",
             "lead_to_conv_pct": "Lead to conv.", "roas": "ROAS", "cac": "Cost/conv."}
    fmt = {**dict.fromkeys(["Impressions", "Visits", "Leads", "Conversions"], "{:,.0f}"),
           **dict.fromkeys(["Spend", "Revenue"], "${:,.0f}"),
           **dict.fromkeys(["Impr. to visit", "Visit to lead", "Lead to conv."], "{:.1f}%"),
           "ROAS": "{:.1f}x", "Cost/conv.": "${:.2f}"}
    st.dataframe(by_channel.rename(columns=names).style.format(fmt, na_rep="n/a"), hide_index=True, width="stretch",
                 placeholder="n/a")
    st.caption("ROAS and cost per conversion do not apply to channels with no ad spend.")
    st.download_button("Download this table (CSV)", by_channel.to_csv(index=False),
                       f"channel_summary_{start}_{end}.csv", "text/csv")

# ---------------------------------------------------------------- Trends
def trend(col, label, key, prefix="", suffix="", height=320):
    fig = go.Figure()
    fig.add_scatter(x=daily["date"], y=daily[col], name="Daily", mode="lines",
                    line=dict(color="#b6d5f8", width=1.5),
                    hovertemplate=f"Daily: {prefix}%{{y:,.4~r}}{suffix}<extra></extra>")
    fig.add_scatter(x=daily["date"], y=daily[col].rolling(7, min_periods=7).mean(), name="7-day average",
                    mode="lines", line=dict(color=BLUE, width=2.5),
                    hovertemplate=f"7-day average: {prefix}%{{y:,.4~r}}{suffix}<extra></extra>")
    style(fig, height, hovermode="x unified", legend=dict(orientation="h", y=1.12, x=0))
    fig.update_yaxes(tickprefix=prefix, ticksuffix=suffix)
    fig.update_xaxes(showgrid=False, tickformat="%b %-d")
    show(fig, key)


with tab_trends:
    options = {"Revenue": ("revenue", "$", ""), "Ad spend": ("spend", "$", ""),
               "Impressions": ("impressions", "", ""), "Visits": ("sessions", "", ""),
               "Leads": ("leads", "", ""), "Conversions": ("conversions", "", ""),
               "Conversion rate": ("conv_rate_pct", "", "%")}
    choice = st.segmented_control("Metric", list(options), default="Revenue") or "Revenue"
    col, pre, suf = options[choice]
    trend(col, choice, "trend", pre, suf, 400)
    if choice == "Conversion rate":
        st.caption("Conversions divided by visits.")

# ---------------------------------------------------------------- Customer health
with tab_health:
    a, b = st.columns(2, gap="large")
    with a:
        st.metric("Open support tickets (daily average)", compact(cur["backlog"]), delta("backlog"),
                  delta_color="inverse")
        trend("support_ticket_backlog", "Tickets", "tickets")
    with b:
        st.metric("Customer satisfaction (out of 100)", f"{cur['csat']:.1f}", delta("csat"))
        trend("csat_score", "CSAT", "csat")

# ---------------------------------------------------------------- AI analyst
with tab_ai:
    st.subheader("Ask Claude about these numbers")
    st.write("Claude reads the totals on screen, never raw or personal data, and writes the summary for you.")
    if not ai_engine.get_api_key():
        # Copied out of the input box, because Streamlit forgets a box's value once it is hidden.
        with st.form("key_form", border=False):
            typed = st.text_input("Claude API key", type="password",
                                  help="Used for this browser session only. It is not saved or shared.")
            if st.form_submit_button("Use this key") and typed:
                st.session_state["visitor_api_key"] = typed.strip()
                st.rerun()
        st.caption("This tab needs a Claude API key. Everything else on the dashboard works without one.")
    else:
        label = f"{start} to {end}"
        kpis = {n: {"value": cur[c] or 0, "delta_pct": change(c)} for n, c in [
            ("Impressions", "impressions"), ("Visits", "sessions"), ("Leads", "leads"),
            ("Conversions", "conversions"), ("Spend", "spend"), ("Revenue", "revenue"),
            ("Paid ROAS", "roas"), ("Cost per paid conversion", "cac")]}
        tasks = {
            "Short briefing": lambda: ai_engine.generate_daily_briefing(daily, kpis, label),
            "Channel comparison": lambda: ai_engine.generate_channel_insights(by_channel),
            "Unusual days": lambda: ai_engine.generate_anomaly_scan(daily),
            "Full report": lambda: ai_engine.generate_full_report(daily, by_channel, kpis, label),
        }
        task = st.segmented_control("What do you need?", [*tasks, "My own question"], default="Short briefing")
        question = st.text_input("Your question", placeholder="Which channel loses the most people after the visit?") \
            if task == "My own question" else ""
        if st.button("Write it", type="primary", disabled=not task or (task == "My own question" and not question)):
            with st.spinner("Reading the numbers..."):
                try:
                    text = tasks[task]() if task in tasks else \
                        ai_engine.ask_custom_question(question, daily, by_channel)
                    st.session_state["ai_result"] = (f"{task} · {label}", text)
                except RuntimeError as e:
                    st.session_state.pop("ai_result", None)
                    st.error(str(e))
        if "ai_result" in st.session_state:
            title, text = st.session_state["ai_result"]
            st.caption(title)
            st.markdown(md(text))
            st.download_button("Download as Markdown", text, "ai_summary.md")
