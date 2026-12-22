"""
Adds the upper-funnel columns (impressions, leads) to the synthetic sample data.

Every number in ops_marketing_data.csv is synthetic. Impressions and leads are
simulated from the existing sessions using an assumed click-through rate and
lead rate per channel, plus noise. The seed is fixed, so reruns match.

Run: python extend_funnel_data.py
"""
import numpy as np
import pandas as pd

PATH = "ops_marketing_data.csv"
CTR = {"Paid Search": 0.050, "Paid Social": 0.011, "Email": 0.035, "Organic": 0.030, "Referral": 0.020}
LEAD_RATE = {"Paid Search": 0.110, "Paid Social": 0.055, "Email": 0.150, "Organic": 0.090, "Referral": 0.100}

rng = np.random.default_rng(42)
df = pd.read_csv(PATH)
ctr = df["channel"].map(CTR) * rng.normal(1, 0.07, len(df)).clip(0.75, 1.25)
rate = df["channel"].map(LEAD_RATE) * rng.normal(1, 0.08, len(df)).clip(0.75, 1.25)
df["impressions"] = (df["sessions"] / ctr).round().astype(int)
# A conversion always passes through the lead stage first.
df["leads"] = np.maximum((df["sessions"] * rate).round(), df["conversions"]).astype(int)

cols = ["date", "channel", "impressions", "sessions", "leads", "conversions", "spend", "revenue",
        "conv_rate_pct", "support_ticket_backlog", "csat_score"]
df[cols].to_csv(PATH, index=False)
