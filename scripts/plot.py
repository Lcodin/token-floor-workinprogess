import os
import sys
from datetime import date
from analyze import ROOT, panel

sys.path.insert(0,str(ROOT/".plot-deps"))
os.environ["MPLCONFIGDIR"]=str(ROOT/".mpl-cache")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

rows=panel()
dates=[date.fromisoformat(r["date"]) for r in rows]
fig,(rates,price)=plt.subplots(2,1,figsize=(8,5.5),sharex=True,layout="constrained")
for field,label,color,marker in [("input_usd_m","Uncached input","#246a8d","o"),("output_usd_m","Output","#974621","s"),("cache_hit_usd_m","Cached input","#42754c","^")]:
    rates.scatter(dates,[r[field] for r in rows],label=label,color=color,marker=marker,s=22)
rates.legend(frameon=False,ncols=3,loc="center left")
rates.set(ylabel="USD / million tokens",title="Original DeepSeek-V3 · standard API tariff")
price.scatter(dates,[r["P_usd_m_requests"] for r in rows],color="#246a8d")
price.set(ylabel="USD / million requests",title="Fixed workload · 1,024 uncached input and 128 output tokens")
for ax in (rates,price):
    ax.set_ylim(bottom=0)
    ax.axvline(date(2025,2,8),ls="--",lw=1,color="gray")
    ax.grid(axis="y",alpha=.22)
price.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.SU,interval=2))
price.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
fig.savefig(ROOT/"reports/weekly_tariffs.png",dpi=160)
