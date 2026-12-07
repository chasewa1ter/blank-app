import numpy as np
import pandas as pd
from config import TICKERS, MARKET, SECTOR, INFLATION, MARKET_RETURN, MONTHS, SIMS, RECESSIONS, GAS_WEIGHTED, MAX_LEVERAGE

CHECKS = [3, 12, 30, 60, 90, 120, 150, 180, 210, 240]


def label(months):
    return f"{months} mo" if months < 12 else f"{months / 12:g} yr"


def toward_peers(df):
    med = df.median(axis=1)
    return df.add(med, axis=0).div(2).where(df.notna(), med, axis=0)


def valuation(close, f):
    price = close[TICKERS]
    mcap = price * f["shares"]
    fcf = f["ocf"] - f["capex"].where(f["capex"] > 0.15 * f["ocf"])
    norm = pd.concat([fcf, fcf.shift(252), fcf.shift(504)]).groupby(level=0).mean()
    mu = toward_peers((norm / mcap).clip(0, 0.15)) + INFLATION
    growth = mu - (f["div"] / mcap).clip(0, 0.1).fillna(0)
    panel = pd.concat({k: v.where(price.notna()).stack() for k, v in
                       {"price": price, "mu": mu, "growth": growth}.items()}, axis=1)
    panel.index.names = ["date", "ticker"]
    return panel.dropna()


def monthly(prices):
    return np.log(prices.resample("ME").last()).diff()


def betas(r, x):
    x = x.reindex(r.index)
    return r.apply(lambda s: s.cov(x) / x[s.notna()].var() if s.notna().sum() >= 24 else np.nan)


def simulate(adj, mkt, now, t, n=SIMS, months=MONTHS, recession=False, seed=0):
    rng = np.random.default_rng(seed)
    m = monthly(mkt[MARKET].loc[:t]).dropna()
    e = monthly(mkt[SECTOR].loc[:t]).dropna()
    r = monthly(adj[TICKERS].loc[:t]).tail(60)
    beta = betas(r, m)
    resid = r.sub(m.reindex(r.index).values[:, None] * beta.values)
    beta = toward_peers(beta.to_frame().T).iloc[0]
    beta_e = toward_peers(betas(r, e).to_frame().T).iloc[0]
    vol = toward_peers(resid.std().to_frame().T).iloc[0]

    drift = np.log(1 + MARKET_RETURN) / 12
    pool = (m - m.mean() + drift).values
    starts = rng.integers(0, len(pool) - 11, size=(n, months // 12 + 1))
    market = pool[starts[..., None] + np.arange(12)].reshape(n, -1)[:, :months]
    if recession:
        pick = rng.integers(len(RECESSIONS), size=n)
        market[:, :24] = np.array([m.loc[s:].values[:24] for s in RECESSIONS])[pick]
        energy = np.array([e.loc[s:].values[:24] for s in RECESSIONS])[pick]

    out = []
    for tk, row in now.iterrows():
        trend = np.log(1 + row["growth"]) / 12
        steps = trend - beta[tk] * drift + beta[tk] * market
        if recession:
            steps[:, :24] = trend - beta_e[tk] * drift + beta_e[tk] * energy
        steps = steps + vol[tk] * rng.standard_normal((n, months))
        q = row["price"] * np.exp(np.percentile(np.cumsum(steps, axis=1), [10, 50, 90], axis=0))
        out.append(pd.DataFrame({"ticker": tk, "month": np.arange(1, months + 1), "price": row["price"],
                                 "mu": row["mu"], "beta": beta[tk], "low": q[0], "median": q[1], "high": q[2]}))
    return pd.concat(out).assign(date=t)


def today(adj, mkt, panel, t):
    now = panel.loc[t]
    base = simulate(adj, mkt, now, t)
    bad = simulate(adj, mkt, now, t, recession=True)
    fc = base.assign(recession=bad["median"].values)
    fc["target_date"] = [t + pd.DateOffset(months=int(k)) for k in fc["month"]]
    return fc


def history(adj, mkt, panel, every=63):
    dates = panel.index.get_level_values("date").unique()
    dates = dates[dates >= "2014-03-01"][::every]
    fc = pd.concat([simulate(adj, mkt, panel.loc[t], t, n=300, months=150) for t in dates])
    return fc[fc["month"].isin(CHECKS)]


def calibrate(fc, close):
    prices = close[TICKERS].stack()
    rows = []
    for k in CHECKS:
        g = fc[fc["month"] == k]
        target = g["date"] + pd.DateOffset(months=k)
        g, target = g[(target <= close.index[-1]).values], target[(target <= close.index[-1]).values]
        when = close.index[close.index.searchsorted(target, side="right") - 1]
        actual = prices.reindex(pd.MultiIndex.from_arrays([when, g["ticker"]])).values
        ok = ~np.isnan(actual)
        g, actual = g[ok], actual[ok]
        rows.append({"horizon": label(k), "checked": len(g),
                     "inside_range": ((actual >= g["low"]) & (actual <= g["high"])).mean() if len(g) else np.nan,
                     "above_median": (actual > g["median"]).mean() if len(g) else np.nan,
                     "actual_vs_median": np.median(actual / g["median"]) if len(g) else np.nan})
    return pd.DataFrame(rows)


def picks(fc, table):
    s = fc[fc["month"] == 12].set_index("ticker").join(table[["fcf_yield", "payout_yield", "net_debt_ocf"]])
    s = s[s["fcf_yield"].notna() & (s["net_debt_ocf"] <= MAX_LEVERAGE)].sort_values(["mu", "fcf_yield"], ascending=False)
    gas = s.index.isin(GAS_WEIGHTED)
    s = pd.concat([s[~gas].head(4), s[gas].head(1)])
    return pd.DataFrame({
        "type": np.where(s.index.isin(GAS_WEIGHTED), "Gas", "Oil"),
        "price": s["price"],
        "mu": s["mu"],
        "median_1y": s["median"] / s["price"] - 1,
        "low_1y": s["low"] / s["price"] - 1,
        "recession_1y": s["recession"] / s["price"] - 1,
        "fcf_yield": s["fcf_yield"],
        "payout_yield": s["payout_yield"],
        "net_debt_ocf": s["net_debt_ocf"],
    })
