"""Turn the raw datasets into small monthly files the app loads.

Run once (adjust paths):
  python prepare_data.py MNE_Top_20_Historical_Data_new.csv gold_usd.zip exhange_rates.xlsx \
      mongolbank-deposit-rate-mnt-monthly-en.csv mongolbank-deposit-rate-fx-monthly-en.csv

Outputs in ./data (all month-end):
  mse_top20_monthly.csv        MSE Top 20 index level (MNT)
  sp500_real_index.csv         real S&P 500 price index (USD), from gold_usd.zip -> gold_drivers_daily.csv
  gold_usd_monthly.csv         COMEX gold, USD per ounce (gold_macro_monthly.csv)
  usd_mnt_monthly.csv          tugrik per US dollar, National Statistics Office
  deposit_rate_mnt_monthly.csv Bank of Mongolia average tugrik deposit rate (%)
  deposit_rate_fx_monthly.csv  Bank of Mongolia average foreign-currency deposit rate (%)

The S&P 500 is price only (no dividends), so it slightly understates the total return.
"""
import sys
import zipfile

import pandas as pd

A = sys.argv[1:]
MSE_CSV = A[0] if len(A) > 0 else "MNE_Top_20_Historical_Data_new.csv"
GOLD_ZIP = A[1] if len(A) > 1 else "gold_usd.zip"
FX_XLSX = A[2] if len(A) > 2 else "exhange_rates.xlsx"
DEP_MNT = A[3] if len(A) > 3 else "mongolbank-deposit-rate-mnt-monthly-en.csv"
DEP_FX = A[4] if len(A) > 4 else "mongolbank-deposit-rate-fx-monthly-en.csv"


def month_end_series(daily: pd.Series) -> pd.Series:
    """Last value of each month, dropping a month that is still in progress."""
    m = daily.resample("ME").last().dropna()
    last_day = daily.index.max()
    if last_day < last_day + pd.offsets.MonthEnd(0) - pd.Timedelta(days=4):
        m = m.iloc[:-1]
    return m


def save(s: pd.Series, name: str, label: str = "level"):
    s = s.rename(label)
    s.to_csv(f"data/{name}", index_label="date")
    print(f"{name:32s} {s.index.min():%Y-%m} -> {s.index.max():%Y-%m}  {len(s)} rows")


# MSE Top 20 (Investing.com export, monthly rows dated the 1st; also works with daily rows)
mse = pd.read_csv(MSE_CSV, encoding="utf-8-sig")
mse["Date"] = pd.to_datetime(mse["Date"], format="%m/%d/%Y")
mse["Price"] = mse["Price"].astype(str).str.replace(",", "").astype(float)
save(month_end_series(mse.sort_values("Date").set_index("Date")["Price"]), "mse_top20_monthly.csv")

# S&P 500 index and gold, from the gold dataset zip
with zipfile.ZipFile(GOLD_ZIP) as z:
    with z.open("gold_drivers_daily.csv") as f:
        d = pd.read_csv(f, usecols=["date", "sp500_close"], parse_dates=["date"])
    with z.open("gold_macro_monthly.csv") as f:
        g = pd.read_csv(f, usecols=["month", "gold_close"])
sp = d.dropna().set_index("date")["sp500_close"]
save(month_end_series(sp), "sp500_real_index.csv")
g["month"] = pd.to_datetime(g["month"]) + pd.offsets.MonthEnd(0)
save(g.dropna().set_index("month")["gold_close"], "gold_usd_monthly.csv")

# Exchange rate: NSO table, row of months then a USD row, newest month first
raw = pd.read_excel(FX_XLSX, header=None)
months = raw.iloc[2, 1:]
usd_row = raw[raw.iloc[:, 0].astype(str).str.strip() == "USD"].iloc[0, 1:]
fx = pd.Series(usd_row.astype(float).values, index=pd.to_datetime(months.astype(str)) + pd.offsets.MonthEnd(0))
save(fx.sort_index().dropna(), "usd_mnt_monthly.csv", "mnt_per_usd")

# Deposit rates (quarterly early on, monthly later), filled forward to every month
for path, out in ((DEP_MNT, "deposit_rate_mnt_monthly.csv"), (DEP_FX, "deposit_rate_fx_monthly.csv")):
    r = pd.read_csv(path)
    s = pd.Series(r.iloc[:, 1].astype(float).values, index=pd.to_datetime(r.iloc[:, 0].astype(str))).sort_index()
    s.index = s.index + pd.offsets.MonthEnd(0)
    s = s.resample("ME").last().ffill()
    save(s, out, "rate_pct")
