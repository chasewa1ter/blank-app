import pandas as pd
from config import TICKERS, BENCH, OIL, GAS, HORIZON


def beta(r, x):
    return r.rolling(252, min_periods=126).cov(x).div(x.rolling(252, min_periods=126).var(), axis=0)


def build(adj, close, f):
    f = {k: v[TICKERS] for k, v in f.items()}
    p = adj[TICKERS]
    r = p.pct_change(fill_method=None)
    r = r.mask(r > 1)
    oil = adj[OIL].pct_change(fill_method=None).clip(-0.3, 0.3)
    gas = adj[GAS].pct_change(fill_method=None).clip(-0.3, 0.3)
    b_oil, b_gas = beta(r, oil), beta(r, gas)

    ocf = f["ocf"].where(f["ocf"] > 0)
    capex = f["capex"].where(f["capex"] > 0.05 * f["ocf"])
    mcap = close[TICKERS] * f["shares"]
    net_debt = f["debt"] - f["cash"].fillna(0)

    raw = {
        "fcf_yield": (f["ocf"] - capex) / mcap,
        "ocf_ev": f["ocf"] / (mcap + net_debt),
        "earn_yield": f["ni"] / mcap,
        "payout_yield": (f["div"].fillna(0) + f["buyback"].fillna(0)) / mcap,
        "book_price": f["equity"] / mcap,
        "net_debt_ocf": net_debt / ocf,
        "reinvest": capex / ocf,
        "beta_oil": b_oil,
        "beta_gas": b_gas,
        "catchup": b_oil.mul(adj[OIL].pct_change(21), axis=0) + b_gas.mul(adj[GAS].pct_change(21), axis=0) - p.pct_change(21),
        "mom_12_1": p.shift(21) / p.shift(252) - 1,
        "rev_1m": p.pct_change(21),
        "vol_3m": r.rolling(63).std(),
        "off_high": p / p.rolling(252).max() - 1,
    }
    raw = pd.concat({k: v.stack() for k, v in raw.items()}, axis=1)
    raw.index.names = ["date", "ticker"]
    raw = raw[raw["rev_1m"].notna()]

    regime = pd.DataFrame({"oil_3m": adj[OIL].pct_change(63), "gas_3m": adj[GAS].pct_change(63)})
    regime.index.name = "date"
    X = raw.groupby(level="date").rank(pct=True).join(regime)

    excess = r.sub(adj[BENCH].pct_change(fill_method=None), axis=0)
    fwd = excess.rolling(HORIZON).sum().shift(-HORIZON).stack()
    fwd.index.names = ["date", "ticker"]
    return X, fwd.reindex(X.index), raw
