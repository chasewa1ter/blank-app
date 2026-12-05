import lightgbm as lgb
import pandas as pd
from config import HORIZON, COST_BPS


def make():
    return lgb.LGBMRegressor(n_estimators=300, learning_rate=0.02, num_leaves=15, min_child_samples=200,
                             subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1)


def training(X, fwd):
    y = fwd.groupby(level="date").rank(pct=True).rename("y")
    return X.join(y).dropna(subset=["y"]).sort_index()


def backtest(X, fwd):
    data = training(X, fwd)
    dates = data.index.get_level_values("date").unique()
    rows, held = [], {"long": set(), "short": set()}
    for i in range(756, len(dates), HORIZON):
        train = data.loc[:dates[i - HORIZON - 1]]
        test = data.loc[dates[i]]
        pred = pd.Series(make().fit(train.drop(columns="y"), train["y"]).predict(test.drop(columns="y")), test.index)
        ret = fwd.loc[dates[i]].reindex(test.index)
        q = pred.rank(pct=True)
        legs = {"long": set(q[q > 0.8].index), "short": set(q[q <= 0.2].index)}
        cost = {k: 2 * COST_BPS / 1e4 * len(v - held[k]) / len(v) for k, v in legs.items()}
        held = legs
        long, short = ret[list(legs["long"])].mean(), ret[list(legs["short"])].mean()
        rows.append({"date": dates[i], "ic": pred.corr(test["y"], method="spearman"),
                     "long": long - cost["long"], "short": short + cost["short"], "peers": ret.mean(),
                     "spread": long - short - cost["long"] - cost["short"]})
    return pd.DataFrame(rows).set_index("date")


def score(X, fwd):
    data = training(X, fwd)
    m = make().fit(data.drop(columns="y"), data["y"])
    today = X.loc[X.index.get_level_values("date").max()]
    importance = pd.Series(m.booster_.feature_importance("gain"), data.columns.drop("y")).sort_values(ascending=False)
    return pd.Series(m.predict(today), today.index).sort_values(ascending=False), importance
