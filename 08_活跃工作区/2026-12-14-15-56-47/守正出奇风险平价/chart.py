import numpy as np, pandas as pd, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import rcParams, ticker

rcParams["font.sans-serif"] = ["PingFang SC", "Hiragino Sans GB", "Arial Unicode MS"]
rcParams["axes.unicode_minus"] = False
rcParams["figure.dpi"] = 150
rcParams["axes.edgecolor"] = "#cccccc"

OUT = "/Users/yangguang/WorkBuddy/2026-12-14-15-56-47/守正出奇风险平价"
raw = pd.read_csv(os.path.join(OUT, "curves_all.csv"), index_col=0, parse_dates=True)
keymap = {"RP(252/月)": "风险平价", "等权50/50": "等权50/50",
          "100%出奇": "100%出奇", "100%守正": "100%守正"}
cur = raw.rename(columns=keymap)

sel = {
    "100%守正":  ("#95a5a6", 1.2),
    "等权50/50": ("#2e86c1", 1.3),
    "风险平价":  ("#c0392b", 2.1),
    "100%出奇":  ("#e59866", 1.4),
}

fig, axes = plt.subplots(3, 1, figsize=(10.5, 11.2),
                         gridspec_kw={"height_ratios": [2.2, 1, 1.25], "hspace": 0.33})

ax = axes[0]
for name, (c, lw) in sel.items():
    ax.plot(cur.index, cur[name]/cur[name].iloc[0], color=c, lw=lw, label=name)
ax.set_yscale("log")
ax.set_yticks([0.6,0.8,1,1.5,2,3,5,8])
ax.yaxis.set_major_formatter(ticker.ScalarFormatter())
ax.yaxis.set_minor_formatter(ticker.NullFormatter())
ax.set_title("图1  累计净值（对数刻度，2021-01-15 = 1）", fontsize=12.5, loc="left", fontweight="bold")
ax.legend(frameon=False, fontsize=9.5, loc="upper left", ncol=2)
ax.grid(alpha=.22, ls="--", lw=.7)

ax = axes[1]
for name, (c, lw) in sel.items():
    nav = cur[name]/cur[name].iloc[0]
    ax.plot(cur.index, nav/nav.cummax()-1, color=c, lw=lw, label=name)
ax.set_title("图2  回撤", fontsize=12.5, loc="left", fontweight="bold")
ax.grid(alpha=.22, ls="--", lw=.7)
ax.yaxis.set_major_formatter(ticker.PercentFormatter(1.0))

# ---- 权重与相关性 ----
d = pd.read_csv(os.path.join(OUT, "nav_returns.csv"), parse_dates=["date"]).set_index("date")
R2 = d[["r_chugao", "r_shouzheng"]].copy(); R2.columns = ["出奇组合", "守正组合"]
START = pd.Timestamp("2021-01-15")
vol = R2.rolling(252).std(ddof=1)*np.sqrt(252)
w_ex = vol["守正组合"]/(vol["出奇组合"]+vol["守正组合"])
me = w_ex.groupby([w_ex.index.year, w_ex.index.month]).tail(1)
me = me[me.index >= START]
wt = me.reindex(R2.index, method="ffill").loc[START:]
corr = R2["出奇组合"].rolling(252).corr(R2["守正组合"])

ax = axes[2]
ax.plot(wt.index, wt, color="#c0392b", lw=1.8, drawstyle="steps-post", label="出奇组合目标权重（左轴）")
ax.axhline(0.5, color="#888", ls=":", lw=1)
ax.set_ylim(0.15, 0.55)
ax.yaxis.set_major_formatter(ticker.PercentFormatter(1.0))
ax.set_ylabel("出奇组合权重")
ax.grid(alpha=.22, ls="--", lw=.7)
ax2 = ax.twinx()
ax2.plot(corr.loc[START:].index, corr.loc[START:], color="#2e86c1", lw=1.2, alpha=.85, label="252日滚动相关（右轴）")
ax2.set_ylim(0.4, 1.0)
ax2.yaxis.set_major_formatter(ticker.PercentFormatter(1.0))
ax2.set_ylabel("相关系数")
ax.set_title("图3  风险平价的出奇组合权重 与 两策略滚动相关性", fontsize=12.5, loc="left", fontweight="bold")
h1,l1 = ax.get_legend_handles_labels(); h2,l2 = ax2.get_legend_handles_labels()
ax.legend(h1+h2, l1+l2, frameon=False, fontsize=9, loc="lower left")

plt.savefig(os.path.join(OUT, "风险平价回测.png"), bbox_inches="tight", facecolor="white")
print("saved")
print("权重区间", round(wt.min(),3), round(wt.max(),3), "均值", round(wt.mean(),3))
print("相关均值", round(corr.loc[START:].mean(),3))
