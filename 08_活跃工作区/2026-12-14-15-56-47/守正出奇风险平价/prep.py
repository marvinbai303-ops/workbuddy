import numpy as np, pandas as pd, json, os

PY = "/Users/yangguang/.workbuddy/binaries/python/envs/default/bin/python3"
SRC = "/Users/yangguang/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/wxid_tutknq7waqea12_5d21/temp/RWTemp/2026-12/fad6f8dca7fb9ac82fc39d4d641086f1/增值内部守正出奇研究.xlsx"
OUT = "/Users/yangguang/WorkBuddy/2026-12-14-15-56-47/守正出奇风险平价"
os.makedirs(OUT, exist_ok=True)

raw = pd.read_excel(SRC, sheet_name=0, header=None)
print("raw shape", raw.shape)

data = raw.iloc[2:].reset_index(drop=True).copy()
data[0] = pd.to_datetime(data[0])
data.columns = ["date","B","C","D","E","F","G","H","I","J"]
for c in ["B","C","D","E","F","G","H","I","J"]:
    data[c] = pd.to_numeric(data[c], errors="coerce")
data = data.sort_values("date").reset_index(drop=True)

# 第3行(2020-01-02)是权重伪值行：B3:E3=0.25(权重), F3=0.0025, H3=1.0025, I3=1, G3=空
data.loc[0, ["B","C","D","E"]] = 0.0     # 累计收益率基期=0
data.loc[0, "F"] = 0.0
data.loc[0, "G"] = 0.0
data.loc[0, "H"] = 1.0                   # 净值基期归一到1
data.loc[0, "I"] = 1.0
# J 为外部粘贴的真实净值，保留原值

cum4 = data[["B","C","D","E"]] / 100.0
nav4 = 1.0 + cum4
r4 = nav4.pct_change()
r4.iloc[0] = 0.0

nav_h = data["H"].astype(float)
nav_i = data["I"].astype(float)
nav_j = data["J"].astype(float)
r_h = nav_h.pct_change(); r_h.iloc[0] = 0.0
r_i = nav_i.pct_change(); r_i.iloc[0] = 0.0
r_j = nav_j.pct_change(); r_j.iloc[0] = 0.0

df = pd.DataFrame({"date": data["date"]})
df[["f_chugao_cum_%"]] = data[["F"]]
df["f_chugao_cum_%"] = data["F"]
for c in ["B","C","D","E"]:
    df[f"cum_{c}"] = data[c]
df["cum_G_kc50"] = data["G"]
df["nav_chugao_H"] = nav_h
df["nav_kc50_I"] = nav_i
df["nav_shouzheng_J"] = nav_j
for i,c in enumerate(["B","C","D","E"]):
    df[f"r_{c}"] = r4.iloc[:,i].values
df["r_chugao"] = r_h
df["r_kc50"] = r_i
df["r_shouzheng"] = r_j

df.to_csv(os.path.join(OUT,"nav_returns.csv"), index=False, float_format="%.10f")

ann = 252
print("样本:", df.date.min().date(), "->", df.date.max().date(), "行数", len(df))
print("首行B-E(应为0):", data.loc[0,["B","C","D","E"]].tolist())

def stat(r):
    r = pd.Series(r).dropna()
    vol = r.std(ddof=1)*np.sqrt(ann)
    return vol

print("\n--- 校验：日频年化波动率(全样本, ddof=1, sqrt252) ---")
print("出奇组合 H :", f"{stat(df.r_chugao[1:]):.4%}")
print("守正组合 J :", f"{stat(df.r_shouzheng[1:]):.4%}")
print("科创50等权 I:", f"{stat(df.r_kc50[1:]):.4%}")
for c in ["B","C","D","E"]:
    print(f"基金{c} :", f"{stat(df[f'r_{c}'][1:]):.4%}")

r_h2 = df.r_chugao.iloc[1:]; r_j2 = df.r_shouzheng.iloc[1:]
print("\n相关系数(日收益):", round(np.corrcoef(r_h2, r_j2)[0,1],4))
print("出奇累计:", f"{nav_h.iloc[-1]/nav_h.iloc[0]-1:.4%}", "守正累计:", f"{nav_j.iloc[-1]/nav_j.iloc[0]-1:.4%}")
