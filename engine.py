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

# Starting assumptions. Term deposit = Bank of Mongolia average tugrik deposit rate (Oct 2026).
# Savings account and bonds are placeholders to check with your bank. Inflation is the Bank of
# Mongolia's August 2026 figure.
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
    """Month-end values from a 'date,<value>' file."""
    df = pd.read_csv(path)
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    val_col = next((c for c in ("level", "close", "price", "rate_pct", "mnt_per_usd") if c in df.columns), df.columns[1])
    s = pd.Series(df[val_col].astype(float).values, index=pd.to_datetime(df[df.columns[0]]))
    return s.sort_index().resample("ME").last().dropna()


def _to_mnt(level_usd: pd.Series, fx: pd.Series) -> pd.Series:
    """Dollar index -> tugrik terms. Before the exchange-rate data starts (2016) we have no
    rate, so those months stay in dollars (a conservative choice: the tugrik fell a lot)."""
    r_usd = level_usd.pct_change()
    r_fx = fx.pct_change().reindex(level_usd.index).fillna(0.0)
    r = ((1 + r_usd) * (1 + r_fx) - 1).dropna()
    return pd.concat([pd.Series([100.0], index=[level_usd.index[0]]), (1 + r).cumprod() * 100])


def load_rates() -> dict[str, pd.Series]:
    """Bank of Mongolia average deposit rates in percent, monthly (tugrik and foreign currency)."""
    return {
        "mnt": _read_level(DATA_DIR / "deposit_rate_mnt_monthly.csv"),
        "fx": _read_level(DATA_DIR / "deposit_rate_fx_monthly.csv"),
    }


def load_series() -> dict[str, Series]:
    fx = _read_level(DATA_DIR / "usd_mnt_monthly.csv")
    dep = load_rates()
    out: dict[str, Series] = {}
    out["mse"] = Series(
        "MSE Top 20", _read_level(DATA_DIR / "mse_top20_monthly.csv"), "MNT",
        "Mongolian Stock Exchange, 20 biggest companies. Monthly prices only, from Jan 2017.",
    )
    out["sp"] = Series(
        "S&P 500", _to_mnt(_read_level(DATA_DIR / "sp500_real_index.csv"), fx), "MNT",
        "The real S&P 500 index from Aug 2000, price only (no dividends, so it slightly understates the return). "
        "Converted to tugrik with past exchange rates from 2016; earlier years are in dollars.",
    )
    out["gold"] = Series(
        "Gold", _to_mnt(_read_level(DATA_DIR / "gold_usd_monthly.csv"), fx), "MNT",
        "COMEX gold futures in US dollars per ounce from Aug 2000, converted to tugrik from 2016; earlier years are in dollars.",
    )
    # dollar savings account: the bank's dollar deposit rate plus the move in USD/MNT
    r_dep = (1 + dep["fx"] / 100) ** (1 / 12) - 1
    r_fx = fx.pct_change().reindex(r_dep.index).fillna(0.0)
    r = ((1 + r_dep) * (1 + r_fx) - 1).iloc[1:]
    usd_level = pd.concat([pd.Series([100.0], index=[r_dep.index[0]]), (1 + r).cumprod() * 100])
    out["usd_dep"] = Series(
        "Dollar savings", usd_level, "MNT",
        "A US dollar bank deposit: the bank's average dollar deposit rate (about 4%) plus how the dollar moved against the tugrik. "
        "Exchange rates are only available from 2016.",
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
        "usd", "Dollar savings account", 2, 1.0, "history",
        "You keep your money in US dollars at the bank. The interest is low (about 4%), but you also gain when the dollar gets stronger against the tugrik.",
        "Most of the past gain came from the tugrik getting weaker, which may not continue. If the tugrik strengthens, you lose.",
    ),
    Product(
        "mix", "Balanced mix", 3, 3.0, "history",
        "Mostly safe stuff (bonds and deposits, 60%) with some stocks (40%) for extra growth. Smaller ups and downs than all stocks.",
        "Still falls in bad years. Give it at least 3 years.",
    ),
    Product(
        "gold", "Gold", 3, 3.0, "history",
        "People buy gold as a store of value, especially when prices rise or markets get nervous. It pays no interest, so you only gain if the price goes up.",
        "Can swing 20% or more in a year and can go sideways for years. Also moves with the dollar rate.",
    ),
    Product(
        "mse", "Mongolian stocks (MSE Top 20)", 4, 3.0, "history",
        "A small slice of the 20 biggest companies on the Mongolian Stock Exchange. When they do well, you do well.",
        "Big swings: it has dropped almost 40% in one stretch. Only money you can leave alone.",
    ),
    Product(
        "sp", "US stocks (S&P 500)", 4, 3.0, "history",
        "A slice of roughly 500 of the biggest US companies. The classic long-term choice for beginners.",
        "Priced in US dollars, so the tugrik exchange rate also moves your result. Part of the past gain came from the tugrik getting weaker, which may not repeat. Fell more than 50% in 2008-09.",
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


HISTORY_SERIES = {"mse": "mse", "sp": "sp", "gold": "gold", "usd": "usd_dep"}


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
    if p.key in HISTORY_SERIES:
        rets = series[HISTORY_SERIES[p.key]].monthly_returns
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
