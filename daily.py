import os
import pandas as pd
from config import ENERGY
import data
import features
import forecast
import model
import news

os.makedirs("output", exist_ok=True)
os.makedirs("data", exist_ok=True)

news.update()
adj, close = data.prices()
f = data.fundamentals(adj.index)
X, fwd, raw = features.build(adj, close, f)
bt = model.backtest(X, fwd)
scores, importance = model.score(X, fwd)
date = X.index.get_level_values("date").max()

ranks, now = X.loc[date], raw.loc[date]
value = pd.concat([ranks[["fcf_yield", "ocf_ev", "earn_yield", "payout_yield", "book_price"]],
                   1 - ranks["net_debt_ocf"]], axis=1).mean(axis=1)
table = pd.DataFrame({
    "score": scores,
    "value_score": value,
    "fcf_yield": now["fcf_yield"],
    "payout_yield": now["payout_yield"],
    "net_debt_ocf": now["net_debt_ocf"],
    "beta_oil": now["beta_oil"],
    "beta_gas": now["beta_gas"],
    "mom_12_1": now["mom_12_1"],
}).join(news.signal()).sort_values("score", ascending=False)
table.index.name = "ticker"
table.insert(0, "rank", range(1, len(table) + 1))
table.round(4).to_csv("output/rankings.csv")
bt.to_csv("output/backtest.csv")
importance.rename("gain").to_csv("output/importance.csv")
open("output/as_of.txt", "w").write(str(date.date()))

path = "data/predictions.csv"
log = scores.rename("score").reset_index().assign(date=date)
if os.path.exists(path):
    log = pd.concat([pd.read_csv(path, parse_dates=["date"]), log]).drop_duplicates(["date", "ticker"], keep="last")
log.to_csv(path, index=False)
live = log.join(fwd.rename("fwd"), on=["date", "ticker"]).dropna()
live.groupby("date").apply(lambda d: d["score"].corr(d["fwd"], method="spearman")).rename("ic").to_csv("output/live.csv")
mkt = data.market()
panel = forecast.valuation(close, f)
fc = forecast.today(adj, mkt, panel, date)
fc.to_csv("output/forecasts.csv", index=False, float_format="%.4f")
picks = forecast.picks(fc, close, f)
picks.to_csv("output/picks.csv", float_format="%.4f")
h = forecast.history(adj, mkt, panel)
energy = h["ticker"].isin(ENERGY)
pd.concat([forecast.calibrate(h[energy], close).assign(stocks="Energy"),
           forecast.calibrate(h[~energy], close).assign(stocks="Everything else")]).to_csv("output/calibration.csv", index=False)

path = "data/forecast_log.csv"
flog = fc[fc["month"].isin(forecast.CHECKS)][["date", "ticker", "month", "price", "low", "median", "high"]]
if os.path.exists(path):
    flog = pd.concat([pd.read_csv(path, parse_dates=["date"]), flog]).drop_duplicates(["date", "ticker", "month"], keep="last")
flog.to_csv(path, index=False, float_format="%.4f")
forecast.calibrate(flog, close).to_csv("output/calibration_live.csv", index=False)
print(f"done: {date.date()}, starter picks (1 yr median): " + ", ".join(f"{t} {c:+.1%}" for t, c in picks["median_1y"].items()))
