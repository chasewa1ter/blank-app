import pandas as pd
import requests
import yfinance as yf
from config import ALL, BENCH, OIL, GAS, MARKET, SECTOR, START, SEC_USER_AGENT, PREDECESSORS

FLOWS = {
    "ocf": ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToExploreAndDevelopOilAndGasProperties", "PaymentsToAcquireOilAndGasPropertyAndEquipment",
              "PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
              "PaymentsToAcquireOilAndGasProperty", "PaymentsToAcquireOilAndGasEquipment",
              "SegmentExpenditureAdditionToLongLivedAssets"],
    "ni": ["NetIncomeLoss", "ProfitLoss"],
    "div": ["PaymentsOfOrdinaryDividends", "PaymentsOfDividendsCommonStock", "PaymentsOfDividends"],
    "buyback": ["PaymentsForRepurchaseOfCommonStock"],
}
LEVELS = {
    "debt": ["LongTermDebt", "LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations", "LongTermNotesAndLoans",
             "LongTermNotesPayable", "SeniorLongTermNotes", "SeniorNotes"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
    "equity": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
}


def prices():
    d = yf.download(ALL + [BENCH, OIL, GAS], start=START, auto_adjust=False, progress=False)
    keep = d["Adj Close"][BENCH].notna()
    return d["Adj Close"][keep].ffill(limit=5), d["Close"][keep].ffill(limit=5)


def market():
    return yf.download([MARKET, SECTOR], start="1993-01-01", auto_adjust=True, progress=False)["Close"]


def sec(url):
    r = requests.get(url, headers={"User-Agent": SEC_USER_AGENT}, timeout=60)
    r.raise_for_status()
    return r.json()


def facts(cik, old=()):
    f = sec(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")
    for c in old:
        for ns, tags in facts(c)["facts"].items():
            for tag, v in tags.items():
                for unit, r in v["units"].items():
                    f["facts"].setdefault(ns, {}).setdefault(tag, {"units": {}})["units"].setdefault(unit, []).extend(r)
    return f


def rows(facts, tag, ns="us-gaap", unit="USD"):
    df = pd.DataFrame(facts["facts"].get(ns, {}).get(tag, {}).get("units", {}).get(unit, []))
    if df.empty:
        return df
    df = df[df["form"].str.startswith(("10-K", "10-Q"))].copy()
    for c in ["start", "end", "filed"]:
        if c in df:
            df[c] = pd.to_datetime(df[c])
    return df.sort_values("filed").drop_duplicates(["start", "end"] if "start" in df else ["end"])


def quarters(df):
    out = []
    for _, g in df.groupby("start"):
        g = g.sort_values("end")
        prev = g["end"].shift().fillna(g["start"])
        g = g.assign(q=g["val"].diff().fillna(g["val"]), days=(g["end"] - prev).dt.days, avail=g["filed"].cummax())
        out.append(g[g["days"].between(80, 100)])
    return pd.concat(out).sort_values("avail").drop_duplicates("end")[["end", "q", "avail"]]


def flow(facts, tags):
    parts = [quarters(d) for d in (rows(facts, t) for t in tags) if not d.empty]
    if not parts:
        return pd.Series(dtype=float)
    q = pd.concat(parts).drop_duplicates("end").sort_values("end")
    ok = (q["end"] - q["end"].shift(3)).dt.days.between(250, 300)
    return pd.Series(q["q"].rolling(4).sum()[ok].values, q["avail"][ok])


def level(facts, tags, ns="us-gaap", unit="USD"):
    parts = [d for d in (rows(facts, t, ns, unit) for t in tags) if not d.empty]
    if not parts:
        return pd.Series(dtype=float)
    d = pd.concat(parts).drop_duplicates("end").sort_values("end")
    return pd.Series(d["val"].values, d["filed"])


def asof(s, dates):
    if s.empty:
        return pd.Series(float("nan"), dates)
    s = s.groupby(level=0).last()
    s.index = s.index + pd.Timedelta(days=1)
    return s.reindex(dates, method="ffill", limit=300)


def fundamentals(dates):
    ciks = {v["ticker"]: v["cik_str"] for v in sec("https://www.sec.gov/files/company_tickers.json").values()}
    out = {}
    for t in ALL:
        f = facts(ciks[t], PREDECESSORS.get(t, []))
        s = {k: flow(f, v) for k, v in FLOWS.items()} | {k: level(f, v) for k, v in LEVELS.items()}
        s["shares"] = level(f, ["EntityCommonStockSharesOutstanding"], "dei", "shares")
        if s["shares"].empty:
            s["shares"] = level(f, ["WeightedAverageNumberOfDilutedSharesOutstanding"], "us-gaap", "shares")
        out[t] = {k: asof(v, dates) for k, v in s.items()}
    return {k: pd.DataFrame({t: out[t][k] for t in ALL}) for k in list(FLOWS) + list(LEVELS) + ["shares"]}
