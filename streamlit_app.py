import os
import altair as alt
import pandas as pd
import streamlit as st
from forecast import label

BLUE, ORANGE = "#257de0", "#f47230"

st.set_page_config(page_title="Energy, power and AI valuation model", layout="wide")
st.title("Energy, power and AI valuation model")

if not os.path.exists("output/forecasts.csv"):
    st.info("No results yet. Run `python daily.py` first.")
    st.stop()

as_of = open("output/as_of.txt").read()
fc = pd.read_csv("output/forecasts.csv", parse_dates=["target_date"])

if os.path.exists("output/picks.csv"):
    st.header(f"Starter picks for {as_of}")
    st.caption("One stock for each area you want covered. In each group, keep companies with their own financial "
               "data and either more cash than debt or debt no higher than the group's typical level (1.5 years of "
               "operating cash flow is always allowed), then take the one with the highest expected yearly return. "
               "Cash yield is free cash flow for energy companies and earnings for everyone else, so fast growers get "
               "no credit for future growth. Quantum and nuclear start-ups mostly lose money, so the pick there is the "
               "steadiest name, not the purest play. Paper-trade it first.")
    pct = {c: st.column_config.NumberColumn(name, format="percent") for c, name in
           [("mu", "Expected return / yr"), ("median_1y", "1 yr median"), ("low_1y", "1 yr bad case (10th pct)"),
            ("recession_1y", "1 yr if recession"), ("median_5y", "5 yr median"), ("cash_yield", "Cash yield"),
            ("payout_yield", "Dividends + buybacks")]}
    st.dataframe(pd.read_csv("output/picks.csv"), hide_index=True, width="stretch", column_config={
        "ticker": "Stock",
        "group": "Group",
        "price": st.column_config.NumberColumn("Price now", format="dollar"),
        "net_debt_ocf": st.column_config.NumberColumn("Net debt / cash flow", format="%.1fx"),
        **pct,
    })

st.header(f"Predicted % change from {as_of}")
st.caption("Each stock's trend comes from its cash yield (3-year average of free cash flow for energy companies, "
           "earnings for everyone else) plus 2.5% inflation, minus dividends. Swings around the trend come from 2,000 simulated S&P 500 paths, replayed from real market "
           "history since 1993 and scaled by each stock's sensitivity to the market. The recession scenario replays "
           "what the energy sector did in the S&P 500's last four big downturns (2000, 2007, 2020, 2022) for "
           "energy companies. Everything else follows the S&P 500 itself in that scenario.")

wide = fc[fc["month"].isin([3, 12, 60, 120, 240])].pivot(index="ticker", columns="month", values="median_chg")
wide.columns = [label(k) for k in wide.columns]
table = (fc[fc["month"] == 1].set_index("ticker")[["group", "price", "mu", "beta"]]
         .join(fc[fc["month"] == 12].set_index("ticker")["recession_chg"].rename("1 yr if recession"))
         .join(wide).reset_index().sort_values(["group", "ticker"]))
pct = {c: st.column_config.NumberColumn(c, format="percent") for c in list(wide.columns) + ["1 yr if recession"]}
st.caption("Median predicted change in price from today. Dividends are on top of this.")
st.dataframe(table, hide_index=True, width="stretch", column_config={
    "ticker": "Stock",
    "group": "Group",
    "price": st.column_config.NumberColumn("Price now", format="dollar"),
    "mu": st.column_config.NumberColumn("Expected return / yr", format="percent"),
    "beta": st.column_config.NumberColumn("S&P 500 beta", format="%.2f"),
    **pct,
})

left, right = st.columns([2, 1])
pick = left.selectbox("Stock", sorted(fc["ticker"].unique()))
span = right.radio("Show the next", [12, 60, 240], format_func=label, horizontal=True)
d = fc[(fc["ticker"] == pick) & (fc["month"] <= span)]
d = d.assign(low=d["low_chg"] + 1, high=d["high_chg"] + 1, median=d["median_chg"] + 1, recession=d["recession_chg"] + 1)
lines = d.melt(id_vars=["target_date", "price"], value_vars=["median", "recession"], var_name="scenario", value_name="value")
lines["scenario"] = lines["scenario"].map({"median": "Normal economy", "recession": "Recession starts now"})
lines = lines.assign(change=lines["value"] - 1, target=lines["value"] * lines["price"])
y = alt.Y("low:Q", scale=alt.Scale(type="log", nice=False), axis=alt.Axis(labelExpr="format(datum.value - 1, '+.0%')"),
          title="Change from today (log scale)")
band = alt.Chart(d).mark_area(opacity=0.18, color=BLUE).encode(x=alt.X("target_date:T", title=None), y=y, y2="high:Q")
line = alt.Chart(lines).mark_line(strokeWidth=2).encode(
    x="target_date:T", y="value:Q",
    color=alt.Color("scenario:N", scale=alt.Scale(range=[BLUE, ORANGE]), legend=alt.Legend(orient="top", title=None)),
    strokeDash=alt.StrokeDash("scenario:N", scale=alt.Scale(range=[[1, 0], [6, 4]]), legend=None),
    tooltip=[alt.Tooltip("target_date:T", title="Date"), "scenario:N", alt.Tooltip("change:Q", title="Median change", format="+.1%"),
             alt.Tooltip("target:Q", title="Median price", format="$,.2f")])
now = alt.Chart(pd.DataFrame({"y": [1]})).mark_rule(color="#888", strokeDash=[2, 2]).encode(y="y:Q")
st.altair_chart(band + line + now, width="stretch")
st.caption("Lines: median forecast. Shaded: 80% range in a normal economy (10th to 90th percentile). Gray: today's price (0%).")

with st.expander(f"Month-by-month forecast for {pick}"):
    cols = ["month", "target_date", "low_chg", "median_chg", "high_chg", "recession_chg", "median"]
    st.dataframe(fc[fc["ticker"] == pick][cols], hide_index=True, width="stretch",
                 column_config={"target_date": st.column_config.DateColumn("Date"),
                                "low_chg": st.column_config.NumberColumn("Low (10th pct)", format="percent"),
                                "median_chg": st.column_config.NumberColumn("Median", format="percent"),
                                "high_chg": st.column_config.NumberColumn("High (90th pct)", format="percent"),
                                "recession_chg": st.column_config.NumberColumn("Median if recession", format="percent"),
                                "median": st.column_config.NumberColumn("Median price", format="dollar")})

st.subheader("How accurate have these forecasts been?")
st.caption("The same method run at past dates (every quarter since 2014, using only data available then), checked "
           "against real prices. A well-calibrated forecast lands inside its 80% range about 80% of the time and "
           "above its median about half the time. Bankrupt and acquired companies are missing, which flatters the "
           "results. 15 to 20 years cannot be checked yet. Outside energy, real prices have run well above the "
           "forecasts: the method gives no credit for growth, and the AI, power and quantum names were chosen as "
           "today's leaders, so their past looks better than anyone could have known. Treat their forecasts as "
           "conservative.")
check = {"stocks": "Stocks", "checked": "Forecasts checked",
         "inside_range": st.column_config.NumberColumn("Inside 80% range", format="percent"),
         "above_median": st.column_config.NumberColumn("Above median", format="percent"),
         "actual_vs_median": st.column_config.NumberColumn("Actual ÷ median forecast", format="%.2f")}
left, right = st.columns(2)
left.markdown("**Historical check**")
left.dataframe(pd.read_csv("output/calibration.csv"), hide_index=True, width="stretch", column_config=check)
right.markdown("**Live check** (forecasts logged by the daily run)")
live = pd.read_csv("output/calibration_live.csv")
if live["checked"].sum():
    right.dataframe(live, hide_index=True, width="stretch", column_config=check)
else:
    right.info("The first live results appear three months after the first daily run.")

st.header("One-month ranking model")
ranks = pd.read_csv("output/rankings.csv")
bt = pd.read_csv("output/backtest.csv", parse_dates=["date"], index_col="date")
importance = pd.read_csv("output/importance.csv", index_col=0)["gain"]
st.caption("Ranks the 28 oil and gas producers on expected return versus the XOP ETF over the next month.")

t = bt["ic"].mean() / bt["ic"].std() * len(bt) ** 0.5
cols = st.columns(4)
cols[0].metric("Backtest IC", f"{bt['ic'].mean():.3f}", help="Average rank correlation between predicted and actual next-month excess returns. 0.03+ sustained is good.")
cols[1].metric("IC t-stat", f"{t:.2f}", help="Above 2 suggests the signal is not luck.")
cols[2].metric("Long-short return / yr", f"{bt['spread'].mean() * 12:.1%}", help="Top fifth minus bottom fifth, after trading costs.")
cols[3].metric("Top fifth vs peers / yr", f"{(bt['long'] - bt['peers']).mean() * 12:.1%}", help="Top-ranked stocks versus the average stock in the group, after trading costs.")
if t < 2:
    st.warning("The backtest has not shown a statistically reliable edge yet. Treat the rankings as research, not trade signals.")

st.dataframe(ranks, hide_index=True, width="stretch", column_config={
    "score": st.column_config.ProgressColumn("Model score", min_value=0, max_value=1, format="%.3f"),
    "value_score": st.column_config.ProgressColumn("Value score", min_value=0, max_value=1, format="%.2f"),
    "fcf_yield": st.column_config.NumberColumn("FCF yield", format="percent"),
    "payout_yield": st.column_config.NumberColumn("Payout yield", format="percent"),
    "net_debt_ocf": st.column_config.NumberColumn("Net debt / cash flow", format="%.1fx"),
    "beta_oil": st.column_config.NumberColumn("Oil beta", format="%.2f"),
    "beta_gas": st.column_config.NumberColumn("Gas beta", format="%.2f"),
    "mom_12_1": st.column_config.NumberColumn("12-month momentum", format="percent"),
    "news_sentiment": st.column_config.NumberColumn("News sentiment (7d)", format="%.2f"),
    "news_count": st.column_config.NumberColumn("Material news (7d)"),
})

left, right = st.columns(2)
left.subheader("Backtest: growth of $1, long-short")
left.line_chart((1 + bt["spread"]).cumprod().rename("Long-short, after costs"), y_label="Growth of $1")
right.subheader("Rank correlation (IC), 12-month average")
right.line_chart(bt["ic"].rolling(12).mean().rename("IC"), y_label="IC")

left, right = st.columns(2)
left.subheader("What drives the ranking model")
left.bar_chart(importance.rename("Importance"), horizontal=True, sort="-Importance")
right.subheader("Live track record")
if os.path.exists("output/live.csv") and len(pd.read_csv("output/live.csv")):
    ic = pd.read_csv("output/live.csv", parse_dates=["date"], index_col="date")["ic"]
    right.metric("Live IC", f"{ic.mean():.3f}", help=f"From {len(ic)} days of logged predictions.")
    right.line_chart(ic.rolling(21, min_periods=1).mean().rename("Live IC"), y_label="IC")
else:
    right.info("Live results appear about a month after the first daily run, once predictions can be checked.")

if os.path.exists("data/news.csv"):
    st.subheader("Recent material news")
    news = pd.read_csv("data/news.csv", parse_dates=["time"])
    news = news[news["material"].astype(bool)].sort_values("time", ascending=False).head(30)
    st.dataframe(news[["time", "ticker", "event", "sentiment", "headline", "url"]], hide_index=True, width="stretch",
                 column_config={"url": st.column_config.LinkColumn("Link", display_text="open")})
