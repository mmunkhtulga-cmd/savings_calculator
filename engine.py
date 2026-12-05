"""Number crunching for the investment guide. No Streamlit in here, so it is easy to test.

Conventions
-----------
* Money is in MNT (₮). Contributions are made at the START of each month.
* Fixed products (savings, term deposit, bonds) grow at a steady yearly rate.
* Stock products are replayed over REAL history: every possible start month is a
  separate "what if you had started then" run, so the bad / typical / good cases are
  actual past outcomes, not averages.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"

# Rough starting assumptions. The first four are placeholders to be checked against your
# bank. Inflation and the policy rate follow Bank of Mongolia releases (Aug-Sep 2026).
DEFAULT_RATES = {
    "savings": 0.07,    # flexible savings account (placeholder)
    "term": 0.12,       # 1-year term deposit (placeholder)
    "bonds": 0.13,      # government bonds (placeholder)
    "inflation": 0.125,  # annual inflation, Aug 2026 (Bank of Mongolia)
}

MIN_WINDOWS = 24  # need at least this many "what if I started then" runs


# --------------------------------------------------------------------------- data
@dataclass
class Series:
    name: str
    level: pd.Series  # month-end index level
    currency: str
    note: str = ""

    @property
    def monthly_returns(self) -> np.ndarray:
        return self.level.pct_change().dropna().to_numpy()

    @property
    def years(self) -> float:
        return (len(self.level) - 1) / 12


def _read_level(path: Path) -> pd.Series:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    date_col = "date"
    val_col = next(c for c in ("level", "adj_close", "close", "price") if c in df.columns)
    df[date_col] = pd.to_datetime(df[date_col])
    s = df.set_index(date_col)[val_col].astype(float).sort_index()
    return s.resample("ME").last().dropna()


def load_series() -> dict[str, Series]:
    out: dict[str, Series] = {}
    out["mse"] = Series(
        "MSE Top 20", _read_level(DATA_DIR / "mse_top20_monthly.csv"), "MNT",
        "Mongolian Stock Exchange, 20 biggest companies. Prices only, daily data from Dec 2016.",
    )
    real = DATA_DIR / "sp500_real_index.csv"
    if real.exists():
        out["sp"] = Series("S&P 500", _read_level(real), "USD", "Real index file.")
    else:
        out["sp"] = Series(
            "S&P 500 (rebuilt)", _read_level(DATA_DIR / "sp500_monthly.csv"), "USD",
            "Rebuilt from ~500 stocks that are in the index today. Looks better than the real "
            "index did, because companies that dropped out are missing.",
        )
    return out


# ------------------------------------------------------------------- simulation
def _monthly(rate_annual: float) -> float:
    return (1 + rate_annual) ** (1 / 12) - 1


def fixed_path(start: float, monthly: float, rate_annual: float, months: int) -> np.ndarray:
    """Balance after each month (length months+1), steady growth."""
    m = _monthly(rate_annual)
    v = np.empty(months + 1)
    v[0] = start
    for t in range(months):
        v[t + 1] = (v[t] + monthly) * (1 + m)
    return v


def required_return(goal: float, start: float, monthly: float, months: int) -> float:
    """Yearly return needed to turn start + monthly saving into goal. <=0 means savings alone do it."""
    if fixed_path(start, monthly, 0.0, months)[-1] >= goal:
        return 0.0
    lo, hi = 0.0, 5.0
    if fixed_path(start, monthly, hi, months)[-1] < goal:
        return float("inf")
    for _ in range(60):
        mid = (lo + hi) / 2
        if fixed_path(start, monthly, mid, months)[-1] >= goal:
            hi = mid
        else:
            lo = mid
    return hi


def monthly_needed(goal: float, start: float, rate_annual: float, months: int) -> float:
    """Monthly saving that reaches goal at a steady rate."""
    grown_start = fixed_path(start, 0.0, rate_annual, months)[-1]
    per_unit = fixed_path(0.0, 1.0, rate_annual, months)[-1]
    return max(0.0, (goal - grown_start) / per_unit)


def months_needed(goal: float, start: float, monthly: float, rate_annual: float, cap_years: int = 50) -> int | None:
    path = fixed_path(start, monthly, rate_annual, cap_years * 12)
    hit = np.nonzero(path >= goal)[0]
    return int(hit[0]) if len(hit) else None


def history_paths(returns: np.ndarray, start: float, monthly: float, months: int) -> tuple[np.ndarray, int]:
    """Replay history. Returns (paths[W, months+1], window_length_used).

    If the horizon is longer than the history allows, we replay the longest window we can and
    carry on at that window's own average yearly return for the remaining months.
    """
    n = len(returns)
    window = min(months, n - MIN_WINDOWS + 1)
    window = max(window, 1)
    starts = np.arange(0, n - window + 1)
    w = len(starts)
    paths = np.empty((w, months + 1))
    paths[:, 0] = start
    v = np.full(w, float(start))
    growth = np.ones(w)
    for t in range(min(window, months)):
        r = returns[starts + t]
        v = (v + monthly) * (1 + r)
        growth *= 1 + r
        paths[:, t + 1] = v
    if months > window:
        m_rate = growth ** (1 / window) - 1  # this window's average monthly return
        for t in range(window, months):
            v = (v + monthly) * (1 + m_rate)
            paths[:, t + 1] = v
    return paths, window


# --------------------------------------------------------------------- products
@dataclass
class Product:
    key: str
    name: str
    risk: int                # 1 (calm) to 5 (wild)
    min_years: float
    kind: str                # "fixed" | "history"
    plain: str               # explain-like-I'm-18
    watch_out: str
    needs_bonds: bool = False
    tag: str = ""
    extra: dict = field(default_factory=dict)


PRODUCTS: list[Product] = [
    Product(
        "savings", "Bank savings account", 1, 0.0, "fixed",
        "Your money sits in the bank and earns a small interest. You can take it out any time.",
        "Interest is usually lower than inflation, so it protects your money but doesn't grow it.",
    ),
    Product(
        "term", "Term deposit", 1, 0.5, "fixed",
        "You lock your money in the bank for a set time (like 1 year) and get a better rate than a normal savings account.",
        "If you pull the money out early, you usually lose some of the interest.",
    ),
    Product(
        "bonds", "Government bonds", 2, 1.0, "fixed",
        "You lend money to the government. They pay you interest and give your money back on a set date.",
        "Your money is tied up until the end date, and selling early may cost you.",
        needs_bonds=True,
    ),
    Product(
        "mix", "Balanced mix", 3, 3.0, "history",
        "Mostly safe stuff (bonds and deposits, 60%) with some stocks (40%) for extra growth. Smaller ups and downs than all stocks.",
        "Still falls in bad years. Give it at least 3 years.",
    ),
    Product(
        "mse", "Mongolian stocks (MSE Top 20)", 4, 3.0, "history",
        "A small slice of the 20 biggest companies on the Mongolian Stock Exchange. When they do well, you do well.",
        "Big swings: it has dropped almost 40% in one stretch. Only money you can leave alone.",
    ),
    Product(
        "sp", "US stocks (S&P 500)", 4, 3.0, "history",
        "A slice of roughly 500 of the biggest US companies. The classic long-term choice for beginners.",
        "Priced in US dollars, so the tugrik exchange rate also moves your result. Fell almost 50% in 2008-09.",
    ),
]


def max_risk_allowed(years: float, money_type: str) -> int:
    """The 'take the least risk that gets you there' guard rail."""
    if years < 1:
        cap = 1
    elif years < 3:
        cap = 2
    elif years < 5:
        cap = 3
    else:
        cap = 4
    if money_type == "need":
        cap = min(cap, 3) if years < 10 else cap
    elif years >= 3:
        cap = min(5, cap + 1)
    return cap


def eligibility(p: Product, years: float, money_type: str, include_bonds: bool) -> tuple[bool, str]:
    if p.needs_bonds and not include_bonds:
        return False, "You switched bonds off."
    if years < p.min_years:
        need = f"{p.min_years:g} year" + ("s" if p.min_years != 1 else "")
        return False, f"Needs at least {need}. Too short for this one."
    if p.risk > max_risk_allowed(years, money_type):
        if money_type == "need":
            return False, "Too bumpy for money you need on a fixed date."
        return False, "Too bumpy for this time frame."
    return True, ""


@dataclass
class Outcome:
    product: Product
    rate: float | None              # fixed products only
    final_bad: float
    final_typ: float
    final_good: float
    chance: float                   # share of outcomes that reach the goal (0-1)
    path_bad: np.ndarray
    path_typ: np.ndarray
    path_good: np.ndarray
    window_years: float | None      # how much history each run used (history products)
    runs: int = 1
    worst_final: float = 0.0
    reaches_goal: bool = False


def evaluate(
    p: Product, goal: float, start: float, monthly: float, months: int,
    rates: dict, series: dict[str, Series],
) -> Outcome:
    if p.kind == "fixed":
        r = rates[p.key]
        path = fixed_path(start, monthly, r, months)
        fin = path[-1]
        return Outcome(p, r, fin, fin, fin, 1.0 if fin >= goal else 0.0, path, path, path,
                       None, 1, fin, fin >= goal)
    if p.key == "mse":
        rets = series["mse"].monthly_returns
    elif p.key == "sp":
        rets = series["sp"].monthly_returns
    else:  # balanced mix: 60% safe (term deposit rate), 40% S&P, rebalanced monthly
        safe_m = _monthly(rates["term"])
        rets = 0.6 * safe_m + 0.4 * series["sp"].monthly_returns
    paths, window = history_paths(rets, start, monthly, months)
    finals = paths[:, -1]
    order = np.argsort(finals)
    pick = lambda q: order[min(len(order) - 1, int(round(q * (len(order) - 1))))]
    ib, it, ig = pick(0.10), pick(0.50), pick(0.90)
    return Outcome(
        p, None, finals[ib], finals[it], finals[ig], float((finals >= goal).mean()),
        paths[ib], paths[it], paths[ig], window / 12, len(finals), float(finals.min()),
        bool(finals[it] >= goal),
    )


def rank(outcomes: list[Outcome]) -> list[Outcome]:
    """Take the least risk that gets you there. If nothing gets there, show the closest."""
    def key(o: Outcome):
        bucket = 2 if o.chance >= 0.7 else 1 if o.chance >= 0.4 else 0
        return (-bucket, o.product.risk if bucket >= 1 else 0, -o.final_typ)
    return sorted(outcomes, key=key)


def history_stats(s: Series) -> dict:
    lvl = s.level
    r = lvl.pct_change().dropna()
    yrs = s.years
    cagr = (lvl.iloc[-1] / lvl.iloc[0]) ** (1 / yrs) - 1
    dd = (lvl / lvl.cummax() - 1)
    yearly = lvl.resample("YE").last().pct_change().dropna()
    return {
        "from": lvl.index[0], "to": lvl.index[-1], "years": yrs,
        "avg_year": cagr,
        "worst_drop": float(dd.min()), "worst_drop_when": dd.idxmin(),
        "worst_year": float(yearly.min()) if len(yearly) else float("nan"),
        "best_year": float(yearly.max()) if len(yearly) else float("nan"),
        "ups": float((r > 0).mean()),
    }


def choose_top3(outcomes: list[Outcome], money_type: str, years: float) -> list[tuple[str, Outcome]]:
    """Pick up to three cards, each with a role label.

    Money you need on a date: the three lowest-risk options that get you there.
    Spare money for 3+ years: one safe, one balanced, one growth pick, so you can see the trade.
    """
    ranked = rank(outcomes)
    if not ranked:
        return []
    if money_type == "need" or years < 3 or len(ranked) < 3:
        labels = ["Best fit", "Also works", "Another way"]
        return list(zip(labels, ranked[:3]))
    safest = ranked[0]
    rest = [o for o in outcomes if o is not safest and o.chance >= 0.4]
    if not rest:
        rest = [o for o in outcomes if o is not safest]
    # prefer growth picks backed by plenty of history (a short, hot streak can flatter a result)
    solid = [o for o in rest if o.product.kind == "fixed" or o.runs >= 60] or rest
    growth = max(solid, key=lambda o: o.final_typ)
    if growth.product.risk <= safest.product.risk:
        return list(zip(["Best fit", "Also works", "Another way"], ranked[:3]))
    middle_pool = [o for o in outcomes if o is not safest and o is not growth]
    target = (safest.product.risk + growth.product.risk) / 2
    middle = min(middle_pool, key=lambda o: (abs(o.product.risk - target), -o.final_typ)) if middle_pool else None
    picks = [("Safest fit", safest)]
    if middle:
        picks.append(("Balanced fit", middle))
    picks.append(("Growth fit", growth))
    return picks
