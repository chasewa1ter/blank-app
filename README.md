# Energy, power and AI valuation model

Runs every weekday and shows three things for 80 US companies across energy, power, AI and quantum computing in a Streamlit dashboard:

1. **Starter picks:** one stock for each area you want covered (`COVER` in `config.py`).
2. **Predicted % change** for every month from the day it runs out to 20 years, with an 80% range and a "recession starts now" scenario.
3. **A one-month ranking** of which oil and gas producers should beat the XOP ETF.

The groups (`GROUPS` in `config.py`):

| Group | Companies |
|---|---|
| Oil producer | 20 US E&Ps (COP, EOG, OXY, DVN, FANG...) |
| Gas producer | EQT, EXE, AR, RRC, CNX, GPOR, CRK, BKV |
| Integrated | XOM, CVX |
| Pipelines & LNG | WMB, KMI, OKE, TRGP, LNG |
| Refiner | MPC, VLO, PSX, DINO, PBF |
| Services | SLB, HAL, BKR, NOV |
| Power for AI | VST, CEG, NRG, TLN |
| Electric utility | NEE, SO, DUK, AEP, D |
| Nuclear | BWXT, LEU, OKLO, SMR |
| Solar & storage | FSLR, NXT, ENPH, FLNC |
| AI | NVDA, AVGO, AMD, MU, MSFT, GOOGL, META, AMZN, ORCL |
| AI infrastructure | GEV, VRT, ETN, PWR, ANET |
| Quantum computing | IBM, IONQ, RGTI, QBTS, QUBT |

The first six are the energy groups (`ENERGY_GROUPS`). Partnerships (MLPs such as ET and EPD), REITs (Equinix, Digital Realty) and foreign filers (BP, Shell, Cameco, TSMC) are left out because their SEC data comes in a different format.

## How it works

| File | What it does |
|---|---|
| `config.py` | Stock list, benchmarks, horizons, assumptions, model name |
| `data.py` | Prices, oil/gas futures and the S&P 500 from Yahoo Finance, fundamentals from SEC EDGAR filings |
| `forecast.py` | Monthly price forecasts, recession scenario and their historical check |
| `features.py` | Builds valuation, balance-sheet, commodity-exposure and momentum features |
| `model.py` | Walk-forward backtest and today's scores (LightGBM) |
| `news.py` | Pulls company news from Finnhub and scores it with Claude |
| `daily.py` | Runs everything and writes `output/` and `data/` |
| `streamlit_app.py` | The dashboard |

**Fundamentals are point-in-time.** Each number from a 10-Q or 10-K is used only from the day after it was filed, and trailing-twelve-month figures are rebuilt from the quarterly filings. That way the backtest never sees information before the market did.

## Predicted % change

For every month from the run date out to 20 years, each stock gets a median predicted % change (and price) and a 10th to 90th percentile range:

- **Trend:** the stock's own valuation. Expected yearly return = cash yield (3-year average, pulled halfway toward its group's median) + 2.5% inflation. Cash yield is free cash flow for the energy groups, whose spending mostly keeps production steady, and earnings for everyone else, whose spending is mostly for growth. Negative yields count as zero. Nothing is added for growth, so fast growers such as AI chip makers get conservative forecasts. Price grows by that minus the dividend yield.
- **Swings:** the S&P 500. The market is simulated 2,000 times by replaying random 12-month stretches of real S&P 500 history since 1993, re-centered on an assumed 6% a year (`MARKET_RETURN`). Each stock moves with it according to its 5-year beta, plus its own stock-specific noise.
- **Recession starts now:** the first two years replay one of the S&P 500's last four big downturns (2000, 2007, 2020, 2022). In those months the stock follows what the energy sector (XLE) actually did, scaled by its beta to the sector. Energy doesn't always fall in a recession: it collapsed in 2008 and 2020 but boomed in 2022. Companies outside the energy groups follow the S&P 500's own path instead, scaled by their market beta.

**Checking it.** `daily.py` reruns the same method at past dates every quarter since 2014, using only data available then, and compares against real prices, separately for energy and everything else. On the Dec 2026 run:
- **Energy:** real prices landed inside the 80% range 78-87% of the time at 3 months to 10 years, and at 0.91-1.11x the median forecast. Well calibrated, leaning slightly optimistic at 1-2.5 years.
- **Everything else:** real prices beat the median 63-79% of the time at 1-5 years and landed at 1.1x (1 year) to 1.8x (5 years) the median forecast. The method gives no credit for growth, and these companies were picked because they're today's AI and power leaders, which makes their history look better than anyone could have known in advance. Treat their forecasts as conservative.

15-20 years can't be checked yet. The daily run also logs its own forecasts, and the dashboard scores them as they come due.

## Starter picks

A simple screen on the forecasts, rerun every day, with one stock for each group in `COVER` (oil, gas, refining, power for AI, electric utilities, nuclear, solar and storage, AI, AI infrastructure, quantum computing):
- the company's own cash yield is available (not filled in from peers)
- it has more cash than debt, or its net debt / operating cash flow is no higher than its group's median, with at least 1.5x always allowed (`MAX_LEVERAGE`). Utilities and power companies carry more debt by design, so they're judged against each other
- in each group, the highest expected yearly return wins (ties broken by cash yield)

Gas producers are listed by hand (`GAS_WEIGHTED`) because price sensitivity doesn't reliably separate them from oil producers. Quantum and small nuclear companies mostly lose money, so the screen favors whichever is steadiest (IBM over pure plays such as IonQ). Treat the list as a starting point for research, not a buy list.

## One-month ranking model

This covers only the 28 oil and gas producers, compared with the XOP ETF.

**Features**, ranked against peers each day:
- **Valuation:** free cash flow yield, operating cash flow / enterprise value, earnings yield, dividend + buyback yield, book / price
- **Balance sheet and discipline:** net debt / operating cash flow, capex / operating cash flow
- **Commodity exposure:** one-year beta to Brent and to Henry Hub gas, plus "catch-up", which is how far a stock lags the move its betas imply from last month's oil and gas prices
- **Price:** 12-month momentum, 1-month reversal, volatility, distance from the 52-week high
- **Regime (not ranked):** 3-month oil and gas price trend, so the model can learn when oil-heavy or gas-heavy names do better

**The target** is each stock's rank on next-month return minus XOP. The backtest retrains every month on past data only, leaving a one-month gap so training labels never overlap the test period. It charges 10 bps per trade.

## Run it

```
pip install -r requirements.txt
export SEC_USER_AGENT="Your Name your@email.com"
python daily.py
streamlit run streamlit_app.py
```

The SEC requires a name and email in the user agent.

News scoring is optional and needs two keys:
- `FINNHUB_API_KEY`: free at finnhub.io
- Claude access: run `ant auth login`, or set `ANTHROPIC_API_KEY`

Without them the news step is skipped. Each run scores up to 10 new articles per company in one request per company. The model is set in `config.py`; `claude-haiku-5-5` is about 40x cheaper per token if cost matters. The news requests use the API's automatic fallback, which retries on another model if a request is declined.

## Run it automatically every weekday

`.github/workflows/daily.yml` runs `daily.py` at 22:30 UTC on weekdays and commits the results. To turn it on:

1. Merge to the default branch.
2. Add repository secrets `SEC_USER_AGENT`, and optionally `ANTHROPIC_API_KEY` and `FINNHUB_API_KEY`.
3. Deploy the app on Streamlit Community Cloud. It will show the latest committed results.

You can also start a run by hand from the Actions tab.

## Reading the results honestly

The price forecasts are a reasoned range, not a prediction you can trade on. The median rests on assumptions: valuation sets the trend, inflation is 2.5%, and the market returns 6%. The range is the more useful part. It shows how far a single energy stock can plausibly move.

As of the first run (Dec 2026), the ranking backtest shows **no reliable edge**:
- the IC (rank correlation between predicted and actual returns) is about 0
- no single feature has a t-stat above 2

One-month returns among E&Ps are dominated by commodity moves, and generic ratios from free data don't predict them. The dashboard shows a warning until the IC t-stat passes 2. Don't trade the rankings until both the backtest and the live track record clear that bar.

Known limitations:
- **Survivorship bias.** Yahoo has no prices for acquired or bankrupt companies (Hess, Marathon, Pioneer, Coterra, Civitas, Chesapeake before 2021...), so they're missing. This flatters any strategy that tilts toward survivors. That's why the dashboard compares the top fifth with the peer average rather than with XOP.
- **Messy XBRL tags.** Companies tag capex, debt and dividends inconsistently, and some (ConocoPhillips capex, for example) use custom tags the free API leaves out. Those values are blank, and the model treats them as missing. Capex under 5% of operating cash flow is treated as a mis-tag and dropped. Companies with several share classes (Alphabet, Meta) report shares per class, which the free API leaves out, so their diluted share count is used instead. A missing debt figure counts as no debt. ExxonMobil moved to a new holding company in 2026 with a new SEC number, so its old filings are merged in (`PREDECESSORS`).
- **Weak link to the S&P 500.** Energy producers' betas to the S&P 500 have been only 0.4-0.9 lately. Oil and gas prices matter more, which is why the recession scenario uses the energy sector's actual behavior.
- **Bankruptcies aren't in the range.** The simulation can't go to zero, and the historical check skips companies that went bust. Real downside is worse than the 10th percentile suggests.
- **News isn't in the model yet.** There's no history of scores to backtest. It's shown next to the rankings and logged daily, so it can be tested once a few months have built up.

Better information, roughly in order of value:
- **Point-in-time data that includes dead companies.** Paid datasets such as Sharadar or Compustat fix survivorship bias and the messy tags.
- **Oil and gas futures curves.** These would replace spot prices in valuation and add oil as a second driver alongside the S&P 500.
- **Macro indicators from FRED.** The yield curve, credit spreads and unemployment could set the recession odds from current conditions instead of history's average.

Where a real edge is more likely to come from:
- **Analyst estimate revisions.** One of the strongest known stock signals; needs a paid source.
- **Valuation at futures-curve prices.** Free cash flow and NAV at the 12-24 month futures strip rather than at spot.
- **Company detail.** Hedge books, drilling inventory depth and reserve life from 10-K tables.
- **Slower horizons.** Valuation signals tend to work over 3-6 months rather than one (change `HORIZON` in `config.py`).
- **The news signal,** once it has history.

Change one thing at a time, and keep a final stretch of history you test only once. Every idea you try makes the best backtest look better than it really is.
