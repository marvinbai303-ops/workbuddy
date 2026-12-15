#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""raw 打分 vs 截面 rank 打分：机制诊断"""
import json, math, statistics
import engine as E


def rankpct(vals):
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    r = [0.0] * len(vals)
    n = len(vals)
    for j, i in enumerate(order):
        r[i] = j / (n - 1) if n > 1 else 0.0
    return r


def spear(a, b):
    ra, rb = rankpct(a), rankpct(b)
    n = len(a); ma = sum(ra) / n; mb = sum(rb) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else 0.0


rec = []
prev_top = None
for i in range(E.SI, E.N):
    if not E.ME[i]:
        continue
    names, m20, m60 = [], [], []
    for k in E.IND_NAMES:
        s = E.IND[k]
        a, b, c = s[i], s[i - 20], s[i - 60]
        if None in (a, b, c):
            continue
        names.append(k); m20.append(a / b - 1); m60.append(a / c - 1)
    if len(names) < 20:
        continue
    std20 = statistics.pstdev(m20); std60 = statistics.pstdev(m60)
    raw = [0.5 * a + 0.5 * b for a, b in zip(m20, m60)]
    r20, r60 = rankpct(m20), rankpct(m60)
    rk = [0.5 * a + 0.5 * b for a, b in zip(r20, r60)]
    top_raw = [names[j] for j in sorted(range(len(raw)), key=lambda z: -raw[z])[:3]]
    top_rk = [names[j] for j in sorted(range(len(rk)), key=lambda z: -rk[z])[:3]]
    overlap = len(set(top_raw) & set(top_rk))
    # 单只极端值对原始得分的支配度：top1 得分 / 中位数
    rec.append(dict(
        date=E.DATES[i][:7], std20=std20, std60=std60,
        w20=std20 / (std20 + std60) if (std20 + std60) > 0 else 0.5,
        rank_corr=spear(raw, rk), overlap=overlap,
        top_raw=top_raw, top_rk=top_rk,
        max_raw=max(raw), med_raw=statistics.median(raw),
        top1_share=(max(raw) - statistics.median(raw)) / (max(raw) - min(raw)) if max(raw) > min(raw) else 0,
    ))
    prev_top = top_rk

n = len(rec)
out = dict(
    n=n,
    std20=statistics.mean(r['std20'] for r in rec),
    std60=statistics.mean(r['std60'] for r in rec),
    w20=statistics.mean(r['w20'] for r in rec),
    rank_corr=statistics.mean(r['rank_corr'] for r in rec),
    overlap=statistics.mean(r['overlap'] for r in rec),
    same3=sum(1 for r in rec if r['overlap'] == 3) / n,
    same0=sum(1 for r in rec if r['overlap'] == 0) / n,
    max_raw_p95=statistics.quantiles([r['max_raw'] for r in rec], n=20)[-1],
)
print('月数', n)
print('截面标准差均值: 20日 %.2f%%  60日 %.2f%%' % (out['std20'] * 100, out['std60'] * 100))
print('原始得分中 20日分量的隐含权重: %.1f%%（设计意图 50%%）' % (out['w20'] * 100))
print('raw 与 rank 排序的秩相关: %.3f' % out['rank_corr'])
print('Top3 重合只数: %.2f；完全一致 %.1f%%；完全不重合 %.1f%%' % (out['overlap'], out['same3'] * 100, out['same0'] * 100))
print('原始得分最高值的 95 分位: %.1f%%' % (out['max_raw_p95'] * 100))
print()
print('样例（前 6 个月）:')
for r in rec[:6]:
    print(' ', r['date'], 'std20=%.2f%% std60=%.2f%% w20=%.0f%%' % (r['std20'] * 100, r['std60'] * 100, r['w20'] * 100),
          '| raw', '/'.join(r['top_raw']), '| rank', '/'.join(r['top_rk']))
json.dump(out, open('rank_diag.json', 'w'), ensure_ascii=False, indent=1)
