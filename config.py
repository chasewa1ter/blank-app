import os

TICKERS = ["COP", "EOG", "OXY", "DVN", "FANG", "EQT", "EXE", "APA", "OVV", "PR",
           "CHRD", "MTDR", "SM", "MGY", "CNX", "AR", "RRC", "CRK", "NOG", "CRGY",
           "GPOR", "MUR", "TALO", "KOS", "CRC", "GRNT", "VTS", "BKV"]
BENCH = "XOP"
OIL = "BZ=F"
GAS = "NG=F"
MARKET = "SPY"
SECTOR = "XLE"
START = "2012-01-01"
HORIZON = 21
COST_BPS = 10
SEC_USER_AGENT = os.environ.get("SEC_USER_AGENT", "energy-valuation-model admin@example.com")
NEWS_MODEL = "claude-opus-5-5"
INFLATION = 0.025
MARKET_RETURN = 0.06
MONTHS = 240
SIMS = 2000
RECESSIONS = ["2000-09", "2007-11", "2020-02", "2022-01"]
GAS_WEIGHTED = ["EQT", "EXE", "AR", "RRC", "CNX", "GPOR", "CRK", "BKV"]
MAX_LEVERAGE = 1.5
