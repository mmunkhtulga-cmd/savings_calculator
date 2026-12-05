"""Turn the raw datasets into small monthly files the app can load fast.

Run once:  python prepare_data.py MNE_Top_20_Historical_Data__1_.csv s_p500.zip

Outputs in ./data:
  - mse_top20_monthly.csv   month-end MSE Top 20 level (MNT index points)
  - sp500_monthly.csv       S&P 500 PROXY, month-end level (start = 100, USD)

About the S&P 500 proxy
-----------------------
The raw file has ~500 individual stocks, not the index itself. We rebuild an index by
weighting each stock by its prior-month dollar volume (price x volume, a stand-in for
market cap), and a stock only counts from the month after it joined the S&P 500.
Stocks that LEFT the index are not in the file, so past returns look better than the
real index did (survivorship bias). For a final version, drop a real index file
(e.g. ^GSPC monthly from Yahoo Finance) into data/sp500_real_index.csv and the app
will use that instead.
"""
import sys, zipfile
import numpy as np
import pandas as pd

MSE_CSV = sys.argv[1] if len(sys.argv) > 1 else "MNE_Top_20_Historical_Data__1_.csv"
SP_ZIP = sys.argv[2] if len(sys.argv) > 2 else "s_p500.zip"


def month_end_series(daily: pd.Series) -> pd.Series:
    """Last price of each month, dropping a month that is still in progress."""
    m = daily.resample("ME").last().dropna()
    last_day = daily.index.max()
    if last_day < last_day + pd.offsets.MonthEnd(0) - pd.Timedelta(days=4):
        m = m.iloc[:-1]
    return m


# ---- MSE Top 20 ------------------------------------------------------------
mse = pd.read_csv(MSE_CSV, encoding="utf-8-sig")
mse["Date"] = pd.to_datetime(mse["Date"], format="%m/%d/%Y")
mse["Price"] = mse["Price"].astype(str).str.replace(",", "").astype(float)
mse = mse.sort_values("Date").set_index("Date")["Price"]
mse_m = month_end_series(mse).rename("level")
mse_m.to_csv("data/mse_top20_monthly.csv", index_label="date")
print("MSE:", mse_m.index.min().date(), "->", mse_m.index.max().date(), len(mse_m), "months")

# ---- S&P 500 proxy -----------------------------------------------------------
with zipfile.ZipFile(SP_ZIP) as z:
    with z.open("sp500_stocks.csv") as f:
        st = pd.read_csv(f, usecols=["date", "close", "volume", "symbol"], parse_dates=["date"])
    with z.open("sp500_companies.csv") as f:
        co = pd.read_csv(f, parse_dates=["date_added"])

st = st.dropna(subset=["close"])
st["dollar_vol"] = st["close"] * st["volume"]
last_day = st["date"].max()
px = st.pivot_table(index="date", columns="symbol", values="close").resample("ME").last()
dv = st.pivot_table(index="date", columns="symbol", values="dollar_vol").resample("ME").mean()
if last_day < last_day + pd.offsets.MonthEnd(0) - pd.Timedelta(days=4):
    px, dv = px.iloc[:-1], dv.iloc[:-1]

rets = px.pct_change(fill_method=None)
added = co.set_index("symbol")["date_added"]
member = pd.DataFrame(True, index=rets.index, columns=rets.columns)
for sym in rets.columns:
    d = added.get(sym)
    if pd.notna(d):
        member.loc[member.index <= d, sym] = False

r = rets.where(member)
w = dv.shift(1).where(member)
basket_ret = ((r * w).sum(axis=1) / w.where(r.notna()).sum(axis=1)).dropna()
level = (1 + basket_ret).cumprod() * 100
level = pd.concat([pd.Series([100.0], index=[px.index[0]]), level]).rename("level")
level.to_csv("data/sp500_monthly.csv", index_label="date")
print("S&P proxy:", level.index.min().date(), "->", level.index.max().date(), len(level), "months,",
      px.shape[1], "stocks")
