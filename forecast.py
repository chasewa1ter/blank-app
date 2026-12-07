import numpy as np
import pandas as pd
from config import ALL, ENERGY, GROUP, COVER, MARKET, SECTOR, INFLATION, MARKET_RETURN, MONTHS, SIMS, RECESSIONS, MAX_LEVERAGE

CHECKS = [3, 12, 30, 60, 90, 120, 150, 180, 210, 240]


def label(months):
    return f"{months} mo" if months < 12 else f"{months / 12:g} yr"


def toward_peers(df):
    med = df.T.groupby(GROUP).transform("median").T
    return df.add(med).div(2).fillna(med)


def peer_fill(s):
    return s.fillna(s.groupby(GROUP).transform("median"))


def valuation(close, f):
    price = close[ALL]
    mcap = price * f["shares"]
    fcf = f["ocf"] - f["capex"].where(f["capex"] > 0.05 * f["ocf"])
    cash = pd.concat([fcf[ENERGY], f["ni"].drop(columns=ENERGY)], axis=1)[ALL]
    norm = pd.concat([cash, cash.shift(252), cash.shift(504)]).groupby(level=0).mean()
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
    r = monthly(adj[ALL].loc[:t]).tail(60)
    beta = betas(r, m)
    resid = r.sub(m.reindex(r.index).values[:, None] * beta.values)
    beta, beta_e, vol = peer_fill(beta), peer_fill(betas(r, e)), peer_fill(resid.std())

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
        if recession and tk in ENERGY:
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
    for c in ["low", "median", "high", "recession"]:
        fc[c + "_chg"] = fc[c] / fc["price"] - 1
    fc.insert(1, "group", fc["ticker"].map(GROUP))
    return fc


def history(adj, mkt, panel, every=63):
    dates = panel.index.get_level_values("date").unique()
    dates = dates[dates >= "2014-03-01"][::every]
    fc = pd.concat([simulate(adj, mkt, panel.loc[t], t, n=300, months=150) for t in dates])
    return fc[fc["month"].isin(CHECKS)]


def calibrate(fc, close):
    prices = close[ALL].stack()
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


def picks(fc, close, f):
    t = fc["date"].iloc[0]
    now = {k: v.loc[t] for k, v in f.items()}
    mcap = close.loc[t] * now["shares"]
    ocf = now["ocf"]
    fcf_yield = (ocf - now["capex"].where(now["capex"] > 0.05 * ocf)) / mcap
    net_debt = now["debt"].fillna(0) - now["cash"].fillna(0)
    s = fc[fc["month"] == 12].set_index("ticker").assign(
        median_5y=fc[fc["month"] == 60].set_index("ticker")["median_chg"],
        cash_yield=fcf_yield.where(fcf_yield.index.isin(ENERGY), now["ni"] / mcap),
        payout_yield=(now["div"].fillna(0) + now["buyback"].fillna(0)) / mcap,
        net_debt_ocf=net_debt / ocf.where(ocf > 0),
        net_cash=net_debt <= 0)
    cap = s.groupby("group")["net_debt_ocf"].transform("median").clip(lower=MAX_LEVERAGE)
    ok = s["cash_yield"].notna() & (s["net_cash"] | (s["net_debt_ocf"] <= cap)) & s["group"].isin(COVER)
    s = s[ok].sort_values(["mu", "cash_yield"], ascending=False).groupby("group").head(1)
    s = s.sort_values("group", key=lambda g: g.map(COVER.index))
    return pd.DataFrame({
        "group": s["group"],
        "price": s["price"],
        "mu": s["mu"],
        "median_1y": s["median_chg"],
        "low_1y": s["low_chg"],
        "recession_1y": s["recession_chg"],
        "median_5y": s["median_5y"],
        "cash_yield": s["cash_yield"],
        "payout_yield": s["payout_yield"],
        "net_debt_ocf": s["net_debt_ocf"],
    })
