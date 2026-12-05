import datetime as dt
import json
import os
import anthropic
import pandas as pd
import requests
from config import TICKERS, NEWS_MODEL

PATH = "data/news.csv"
SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "n": {"type": "integer"},
                    "event": {"type": "string", "enum": ["earnings", "guidance", "production", "m&a", "capital_return",
                                                         "debt", "regulatory", "commodity", "management", "other"]},
                    "sentiment": {"type": "number"},
                    "material": {"type": "boolean"},
                },
                "required": ["n", "event", "sentiment", "material"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}
SYSTEM = ("You are an equity analyst covering US oil and gas producers. For each numbered article, judge how it "
          "changes the named company's value relative to its E&P peers. sentiment runs from -1 (clearly bad for "
          "value) to 1 (clearly good). material is true only when the article has new, company-specific "
          "information that could move the stock, not general market commentary, price recaps or listicles.")


def fetch(ticker):
    today = dt.date.today()
    r = requests.get("https://finnhub.io/api/v1/company-news", timeout=30, params={
        "symbol": ticker, "from": str(today - dt.timedelta(days=3)), "to": str(today),
        "token": os.environ["FINNHUB_API_KEY"]})
    r.raise_for_status()
    return r.json()


def score(client, ticker, items):
    text = "\n\n".join(f"[{n}] {a['headline']}\n{a['summary']}" for n, a in enumerate(items))
    r = client.beta.messages.create(
        model=NEWS_MODEL,
        max_tokens=8000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=SYSTEM,
        messages=[{"role": "user", "content": f"Company: {ticker}\n\n{text}"}],
    )
    if r.stop_reason != "end_turn":
        return []
    return json.loads(next(b.text for b in r.content if b.type == "text"))["items"]


def update():
    if not os.environ.get("FINNHUB_API_KEY"):
        print("FINNHUB_API_KEY not set, skipping news")
        return
    old = pd.read_csv(PATH) if os.path.exists(PATH) else pd.DataFrame(columns=["id", "ticker"])
    seen = set(zip(old["id"], old["ticker"]))
    client = anthropic.Anthropic()
    new = []
    for t in TICKERS:
        items = [a for a in fetch(t) if (a["id"], t) not in seen]
        items = sorted(items, key=lambda a: a["datetime"], reverse=True)[:10]
        if not items:
            continue
        for s in score(client, t, items):
            if 0 <= s["n"] < len(items):
                a = items[s["n"]]
                new.append({"id": a["id"], "ticker": t, "time": pd.to_datetime(a["datetime"], unit="s"),
                            "headline": a["headline"], "source": a["source"], "url": a["url"],
                            "event": s["event"], "sentiment": s["sentiment"], "material": s["material"]})
    pd.concat([old, pd.DataFrame(new)]).to_csv(PATH, index=False)
    print(f"scored {len(new)} new articles")


def signal(days=7):
    if not os.path.exists(PATH):
        return pd.DataFrame(columns=["news_sentiment", "news_count"])
    df = pd.read_csv(PATH, parse_dates=["time"])
    df = df[df["material"].astype(bool) & (df["time"] > pd.Timestamp.now() - pd.Timedelta(days=days))]
    return df.groupby("ticker").agg(news_sentiment=("sentiment", "mean"), news_count=("id", "count"))
