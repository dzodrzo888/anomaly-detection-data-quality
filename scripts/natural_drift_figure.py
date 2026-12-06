"""Describe the clean reference: column types, owning service, share of nulls, and a figure of the natural
drift (weekly volume, median price, median delivery time). Writes results/figures/r9_natural_drift.png.
"""
import pandas as pd, numpy as np, warnings
warnings.filterwarnings("ignore")
from dq.etl import load_clean
from dq.placement import OWNER
from dq.config import TS_FORMAT
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
c = load_clean()
print(c.shape); print(list(c.columns))
for col in c.columns:
    print(f"{col:28s} {str(c[col].dtype):10s} {OWNER.get(col,'-'):14s} null%={100*c[col].isna().mean():.2f}")
ts = pd.to_datetime(c["purchase_ts"], format=TS_FORMAT)
dl = (pd.to_datetime(c["delivered_customer_ts"], format=TS_FORMAT, errors="coerce") - ts).dt.total_seconds()/86400
w = pd.DataFrame({"wk": ts.dt.to_period("W-SUN").dt.start_time, "price": pd.to_numeric(c["price"]), "dl": dl})
g = w.groupby("wk").agg(n=("price","size"), price=("price","median"), dl=("dl","median"))
g = g[(g.index >= "2017-01-01") & (g.index < "2018-08-27")]
print(g.describe().round(2)); print(len(g))
print(g.loc["2018-05-14":"2018-06-18"])
fig, ax = plt.subplots(3, 1, figsize=(7.5, 6.2), sharex=True)
for a, col, lab in zip(ax, ["n","price","dl"], ["Počet položek za týden","Medián ceny položky (BRL)","Medián doby doručení (dny)"]):
    y = g[col] if col == "n" else g[col].where(g["n"] >= 100)
    a.plot(g.index, y, color="#2b5c8a", lw=1.4)
    a.set_ylabel(lab, fontsize=8.5); a.grid(alpha=.3)
    a.axvline(pd.Timestamp("2018-01-01"), color="grey", ls="--", lw=1)
    a.axvspan(pd.Timestamp("2018-05-21"), pd.Timestamp("2018-06-03"), color="#e8a33d", alpha=.3)
    a.tick_params(labelsize=8)
ax[0].text(pd.Timestamp("2017-01-15"), ax[0].get_ylim()[1]*0.9, "trénovací data 2017", fontsize=8)
ax[0].text(pd.Timestamp("2018-01-08"), ax[0].get_ylim()[1]*0.9, "testovací data 2018", fontsize=8)
fig.tight_layout(); from dq.config import FIGURES_DIR
fig.savefig(FIGURES_DIR / "r9_natural_drift.png", dpi=200)
