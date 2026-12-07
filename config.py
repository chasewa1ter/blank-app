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
GROUPS = {
    "Oil producer": [t for t in TICKERS if t not in GAS_WEIGHTED],
    "Gas producer": GAS_WEIGHTED,
    "Integrated": ["XOM", "CVX"],
    "Pipelines & LNG": ["WMB", "KMI", "OKE", "TRGP", "LNG"],
    "Refiner": ["MPC", "VLO", "PSX", "DINO", "PBF"],
    "Services": ["SLB", "HAL", "BKR", "NOV"],
    "Power for AI": ["VST", "CEG", "NRG", "TLN"],
    "Electric utility": ["NEE", "SO", "DUK", "AEP", "D"],
    "Nuclear": ["BWXT", "LEU", "OKLO", "SMR"],
    "Solar & storage": ["FSLR", "NXT", "ENPH", "FLNC"],
    "AI": ["NVDA", "AVGO", "AMD", "MU", "MSFT", "GOOGL", "META", "AMZN", "ORCL"],
    "AI infrastructure": ["GEV", "VRT", "ETN", "PWR", "ANET"],
    "Quantum computing": ["IBM", "IONQ", "RGTI", "QBTS", "QUBT"],
}
ENERGY_GROUPS = ["Oil producer", "Gas producer", "Integrated", "Pipelines & LNG", "Refiner", "Services"]
COVER = ["Oil producer", "Gas producer", "Refiner", "Power for AI", "Electric utility", "Nuclear",
         "Solar & storage", "AI", "AI infrastructure", "Quantum computing"]
GROUP = {t: g for g, ts in GROUPS.items() for t in ts}
ALL = list(GROUP)
ENERGY = [t for g in ENERGY_GROUPS for t in GROUPS[g]]
MAX_LEVERAGE = 1.5
PREDECESSORS = {"XOM": [34088]}
