#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""动量信号诊断：IC、分组收益、纯信号净值"""
import json, collections
import engine as E


def rank(x):
    o = sorted(range(len(x)), key=lambda i: x[i])
    r = [0] * len(x)
    for j, i in enumerate(o):
        r[i] = j
    return r


def spear(a, b):
    ra, rb = rank(a), rank(b)
    n = len(a); ma = sum(ra) / n; mb = sum(rb) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else 0.0


ics = {'m20': [], 'm60': [], 'combo': []}
months = []
nav_top3 = 1.0; nav_eq = 1.0; nav_bot3 = 1.0
curve = []
for i in range(E.SI, E.N - 5):
    if not E.ME[i]:
        continue
    j = min(i + 21, E.N - 1)
    rows = []
    for k in E.IND_NAMES:
        s = E.IND[k]
        if None in (s[i], s[i - 20], s[i - 60], s[j]):
            continue
        rows.append((k, s[i] / s[i - 20] - 1, s[i] / s[i - 60] - 1, s[j] / s[i] - 1))
    if len(rows) < 20:
        continue
    m20 = [r[1] for r in rows]; m60 = [r[2] for r in rows]; nx = [r[3] for r in rows]
    combo = [0.5 * a + 0.5 * b for a, b in zip(m20, m60)]
    ics['m20'].append(spear(m20, nx))
    ics['m60'].append(spear(m60, nx))
    ics['combo'].append(spear(combo, nx))
    order = sorted(range(len(rows)), key=lambda z: -combo[z])
    top = order[:3]; bot = order[-3:]
    r_top = sum(nx[z] for z in top) / 3
    r_bot = sum(nx[z] for z in bot) / 3
    r_eq = sum(nx) / len(nx)
    nav_top3 *= (1 + r_top); nav_bot3 *= (1 + r_bot); nav_eq *= (1 + r_eq)
    months.append((E.DATES[i][:7], r_top, r_bot, r_eq, combo[order[0]]))
    curve.append([E.DATES[i][:7], round(nav_top3, 4), round(nav_eq, 4), round(nav_bot3, 4)])

res = dict(
    ic={k: dict(mean=sum(v) / len(v), pos=sum(1 for x in v if x > 0) / len(v), n=len(v)) for k, v in ics.items()},
    n_months=len(months),
    nav_top3=nav_top3, nav_eq=nav_eq, nav_bot3=nav_bot3,
    curve=curve[::1],
)
yrs = len(months) / 12.0
res['cagr'] = dict(top3=nav_top3 ** (1 / yrs) - 1, eq=nav_eq ** (1 / yrs) - 1, bot3=nav_bot3 ** (1 / yrs) - 1)
yr = collections.OrderedDict()
for m, rt, rb, re_, _ in months:
    y = m[:4]; yr.setdefault(y, [1.0, 1.0, 1.0])
    yr[y][0] *= 1 + rt; yr[y][1] *= 1 + re_; yr[y][2] *= 1 + rb
res['annual'] = {y: [round(v[0] - 1, 4), round(v[1] - 1, 4), round(v[2] - 1, 4)] for y, v in yr.items()}
json.dump(res, open('diagnostics.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(dict(ic=res['ic'], cagr=res['cagr'], n=res['n_months']), ensure_ascii=False, indent=1))
print('annual', res['annual'])
