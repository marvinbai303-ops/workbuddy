"""Parse PBOC official open-market announcements -> daily OMO net injection.

Sources (downloaded from www.pbc.gov.cn):
  - 公开市场业务交易公告  (col 125475) : daily O/N and occasionally 7D/14D reverse repo
  - 公开市场逆回购招标公告 (col 5492845): 7D/14D reverse repo tenders and 3M/6M outright (买断式) reverse repo
  - 中期限借贷便利招标公告 (col 125873) : monthly 1Y MLF
Trading calendar: union of announcement dates + fuyao market calendar (raw2/fy_calendar.json)
"""
import re, html, json, glob
from datetime import date, timedelta
from collections import defaultdict, Counter
import csv, os

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
def read_html_text(f):
    h = open(f, encoding='utf-8', errors='ignore').read()
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', h, flags=re.S)
    t = html.unescape(re.sub(r'<[^>]+>', '\n', t))
    lines = [x.strip() for x in t.splitlines() if x.strip()]
    try:
        k = next(i for i, x in enumerate(lines) if '文章来源' in x)
        j = next(i for i in range(k, len(lines)) if lines[i] == '关闭窗口')
        s = ' '.join(lines[j+1:])
    except StopIteration:
        s = ' '.join(lines)
    s = re.split(r'打印本页', s)[0]
    s = re.sub(r'\s+', ' ', s)
    s = re.sub(r'(?<=[\d.])\s+(?=\d)', '', s)          # "1. 25" -> 1.25
    s = re.sub(r'(?<=\d)\s+(?=亿元|%|天|个月|年|月|日|期|年)', '', s)
    return s.strip()

def d(s):  # 'YYYY-MM-DD'
    y, m, dd = map(int, s.split('-')); return date(y, m, dd)
def iso(x): return x.isoformat()

# ---- trading calendar ----
trade_items = {x['id']: x for x in json.load(open(os.path.join(BASE, 'list_items.json')))}
buyout_items = {x['id']: x for x in json.load(open(os.path.join(BASE, 'buyout_items.json')))}
mlf_items = {x['id']: x for x in json.load(open(os.path.join(BASE, 'mlf_items.json')))}
cal = set()
for x in trade_items.values(): cal.add(d(x['date']))
for x in buyout_items.values(): cal.add(d(x['date']))
for x in mlf_items.values(): cal.add(d(x['date']))
fycal = json.load(open(os.path.join(ROOT, 'raw2/fy_calendar.json')))
for it in fycal['data']['item']:
    ds = it['date']; cal.add(date(int(ds[:4]), int(ds[4:6]), int(ds[6:8])))
# sanity: Nov 2026 weekdays count vs announcements
MAXCAL = max(cal)
def roll(dt):
    if dt > MAXCAL:
        while dt.weekday() >= 5:
            dt += timedelta(days=1)
        return dt
    while dt not in cal:
        dt += timedelta(days=1)
    return dt
def next_trading_day(dt):
    dt += timedelta(days=1)
    return roll(dt)

# ---- parse 交易公告 ----
ops = []           # dict(op_date, term, amount, maturity, kind, source_id)
issues = []        # anomalies
zero_days = set()
dup = []
for f in sorted(glob.glob(os.path.join(BASE, 'detail/trade_*.html'))):
    sid = f.split('trade_')[1][:-5]
    meta = trade_items.get(sid, {})
    txt = read_html_text(f)
    if '央行票据' in txt:          # central bank bills (HK CMU) - not OMO reverse repo
        continue
    if '操作量为零' in txt:
        zero_days.add(meta.get('date')); continue
    found = re.findall(r'开展(?:了)?(\d+)亿元([^，。；]{0,24}?)逆回购操作', txt)
    if not found:
        if '逆回购' in txt or '亿元' in txt:
            issues.append(('no_parse', sid, meta.get('date'), txt[:160]))
        continue
    dm = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', txt)
    opd = date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3))) if dm else d(meta['date'])
    if meta.get('date') and iso(opd) != meta['date']:
        issues.append(('date_mismatch', sid, meta['date'], iso(opd)))
    for amt, rawterm in found:
        term = rawterm.replace('期', '')
        if term == '隔夜':
            mat = next_trading_day(opd)
        else:
            m = re.match(r'(\d+)天', term)
            if not m:
                issues.append(('term?', sid, rawterm)); continue
            mat = roll(opd + timedelta(days=int(m.group(1))))
        ops.append(dict(op_date=iso(opd), term=term, amount=int(amt), maturity=iso(mat),
                        kind='reverse', source=sid, title=meta.get('title','')))

# ---- parse 买断式/招标公告 ----
buyout_ops = []
for f in sorted(glob.glob(os.path.join(BASE, 'detail/buyout_*.html'))):
    sid = f.split('buyout_')[1][:-5]
    meta = buyout_items.get(sid, {})
    txt = read_html_text(f)
    dm = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', txt)
    if not dm: issues.append(('buyout_no_date', sid, txt[:120])); continue
    opd = date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)))
    if '买断式逆回购' in txt:
        mm = re.search(r'到期日为(\d{4})年(\d{1,2})月(\d{1,2})日', txt)
        explicit_mat = date(int(mm.group(1)), int(mm.group(2)), int(mm.group(3))) if mm else None
        # multi-tranche table: "3个月（91天）8000亿元 6个月（182天）6000亿元"
        table_tr = re.findall(r'(\d+)个月\s*（\s*(\d+)\s*天）\s*(\d+)\s*亿元', txt)
        m1 = re.search(r'开展(\d+)亿元买断式逆回购操作[，,]?期限为([^，。]+)', txt)
        if len(table_tr) >= 2 and (not m1 or sum(int(a) for _,_,a in table_tr) != int(m1.group(1)) or '具体情况' in txt):
            for months, days, amt in table_tr:
                mat = explicit_mat if (explicit_mat and len(table_tr)==1) else opd + timedelta(days=int(days))
                buyout_ops.append(dict(op_date=iso(opd), term=f'买断式{months}个月', amount=int(amt),
                                       maturity=iso(roll(mat)), kind='buyout', source=sid, title=meta.get('title','')))
        elif m1 and not table_tr:
            amt = int(m1.group(1)); term_raw = m1.group(2)
            daysm = re.search(r'（(\d+)天）|\((\d+)天\)', term_raw)
            days = int(daysm.group(1) or daysm.group(2)) if daysm else None
            if explicit_mat: mat = explicit_mat
            elif days: mat = opd + timedelta(days=days)
            else:
                issues.append(('buyout_no_mat', sid, txt[:200])); continue
            buyout_ops.append(dict(op_date=iso(opd), term='买断式'+term_raw.split('（')[0], amount=amt,
                                   maturity=iso(roll(mat)), kind='buyout', source=sid, title=meta.get('title','')))
        else:
            issues.append(('buyout_parse', sid, txt[:200])); continue
    elif re.search(r'\d+天期逆回购操作', txt):
        m = re.search(r'开展(\d+)亿元(\d+)天期逆回购操作', txt)
        if not m: issues.append(('tender_parse', sid, txt[:200])); continue
        amt = int(m.group(1)); days = int(m.group(2))
        mat = roll(opd + timedelta(days=days))
        ops.append(dict(op_date=iso(opd), term=f'{days}天', amount=amt, maturity=iso(mat),
                        kind='reverse', source=sid, title=meta.get('title','')))
    else:
        # 7D announcement on 11-25 (no 期 word?) or other: log
        issues.append(('buyout_other', sid, txt[:160]))

# dedupe exact (op_date, term, amount) across sources
seen = set(); all_ops = []
for x in ops + buyout_ops:
    key = (x['op_date'], x['term'], x['amount'], x['kind'])
    if key in seen:
        dup.append(x); continue
    seen.add(key); all_ops.append(x)

# ---- MLF monthly ----
mlf = []
for f in sorted(glob.glob(os.path.join(BASE, 'detail/mlf_*.html'))):
    sid = f.split('mlf_')[1][:-5]
    txt = read_html_text(f)
    m = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日.*?开展(\d+)亿元.*?(?:MLF操作|中期借贷便利（MLF）操作|中期借贷便利\(MLF\)操作)', txt)
    if not m: issues.append(('mlf_parse', sid, txt[:160])); continue
    if '1年' in txt:
        y, mo, dd, amt = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
        mlf.append(dict(op_date=f'{y}-{mo:02d}-{dd:02d}', amount=amt, term='1Y', source=sid))

# ---- daily series 2026-01-01..2026-12-15 ----
START, END = date(2026,1,1), date(2026,12,15)
series_days = sorted(x for x in cal if START <= x <= END)
new_rev = defaultdict(int); mat_rev = defaultdict(int)
new_buy = defaultdict(int); mat_buy = defaultdict(int)
rev_detail_new = defaultdict(Counter); rev_detail_mat = defaultdict(Counter)
buy_detail_new = defaultdict(Counter); buy_detail_mat = defaultdict(Counter)
for x in all_ops:
    amt = x['amount']; od = d(x['op_date']); md = d(x['maturity'])
    if START <= od <= END:
        if x['kind']=='reverse': new_rev[od]+=amt; rev_detail_new[od][x['term']]+=amt
        else: new_buy[od]+=amt; buy_detail_new[od][x['term']]+=amt
    if START <= md <= END:
        if x['kind']=='reverse': mat_rev[md]+=amt; rev_detail_mat[md][x['term']]+=amt
        else: mat_buy[md]+=amt; buy_detail_mat[md][x['term']]+=amt
fy_set = set()
for it in fycal['data']['item']:
    ds = it['date']; fy_set.add(date(int(ds[:4]), int(ds[4:6]), int(ds[6:8])))
rows=[]
for dt in series_days:
    nr, mr, nb, mb = new_rev[dt], mat_rev[dt], new_buy[dt], mat_buy[dt]
    rows.append(dict(date=iso(dt), is_stock_trading_day=int(dt in fy_set), reverse_new=nr, reverse_mat=mr, reverse_net=nr-mr,
                     buyout_new=nb, buyout_mat=mb, buyout_net=nb-mb, omo_net=nr-mr+nb-mb,
                     reverse_new_on=rev_detail_new[dt].get('隔夜',0),
                     reverse_new_7d=rev_detail_new[dt].get('7天',0),
                     reverse_new_14d=rev_detail_new[dt].get('14天',0),
                     reverse_mat_on=rev_detail_mat[dt].get('隔夜',0),
                     reverse_mat_7d=rev_detail_mat[dt].get('7天',0),
                     reverse_mat_14d=rev_detail_mat[dt].get('14天',0),
                     buyout_new_3m=sum(v for k,v in buy_detail_new[dt].items() if '3个月' in k),
                     buyout_new_6m=sum(v for k,v in buy_detail_new[dt].items() if '6个月' in k),
                     buyout_mat_3m=sum(v for k,v in buy_detail_mat[dt].items() if '3个月' in k),
                     buyout_mat_6m=sum(v for k,v in buy_detail_mat[dt].items() if '6个月' in k)))

outdir=os.path.join(ROOT,'data'); os.makedirs(outdir, exist_ok=True)
with open(os.path.join(outdir,'daily_omo_net_2026.csv'),'w',newline='',encoding='utf-8-sig') as fh:
    w=csv.DictWriter(fh,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

# monthly aggregates
mon=defaultdict(lambda: Counter())
for r in rows:
    m=r['date'][:7]; mon[m]['reverse_new']+=r['reverse_new']; mon[m]['reverse_mat']+=r['reverse_mat']
    mon[m]['buyout_new']+=r['buyout_new']; mon[m]['buyout_mat']+=r['buyout_mat']
    mon[m]['omo_net']+=r['omo_net']
    mon[m]['on_net']+=r['reverse_new_on']-r['reverse_mat_on']
    mon[m]['term_net']+=r['reverse_new_7d']+r['reverse_new_14d']-r['reverse_mat_7d']-r['reverse_mat_14d']
with open(os.path.join(outdir,'monthly_omo_net_2026.csv'),'w',newline='',encoding='utf-8-sig') as fh:
    w=csv.writer(fh); w.writerow(['month','reverse_new','reverse_mat','reverse_net','on_net','term_net','buyout_new','buyout_mat','buyout_net','omo_net'])
    for m in sorted(mon):
        c=mon[m]; w.writerow([m,c['reverse_new'],c['reverse_mat'],c['reverse_new']-c['reverse_mat'],c['on_net'],c['term_net'],c['buyout_new'],c['buyout_mat'],c['buyout_new']-c['buyout_mat'],c['omo_net']])

# MLF monthly net
mlfsum=defaultdict(int)
for x in mlf: mlfsum[x['op_date'][:7]]+=x['amount']
mlf_rows=[]
for y,mo in [(2026,m) for m in range(1,13)]:
    k=f'{y}-{mo:02d}'; prev=f'{y-1}-{mo:02d}'
    op=mlfsum.get(k,0); mat=mlfsum.get(prev,0)
    if k<='2026-11' and (op or mat):
        mlf_rows.append(dict(month=k, mlf_op=op, mat_prior_year=mat, mlf_net=op-mat))
with open(os.path.join(outdir,'monthly_mlf_net_2026.csv'),'w',newline='',encoding='utf-8-sig') as fh:
    w=csv.DictWriter(fh,fieldnames=['month','mlf_op','mat_prior_year','mlf_net']); w.writeheader(); w.writerows(mlf_rows)

# validation checks (PBOC/media reported values)
checks={}
def get(dt):
    r=[x for x in rows if x['date']==dt]; return r[0] if r else None
for dt,exp in [('2026-12-02',-11910),('2026-12-03',-2550),('2026-12-04',-2280),('2026-12-08',-1190)]:
    r=get(dt); checks[dt]={'reverse_net':r['reverse_net'] if r else None,'expected_reverse':exp,'match':bool(r and r['reverse_net']==exp),
                           'omo_net_incl_buyout':r['omo_net'] if r else None}
# Nov 2026 PBOC monthly tool table (media quoted): O/N +835; other-term + buyout = -5490; buyout alone -3000
c=mon.get('2026-11',{})
term_all=c.get('term_net',0)+c.get('buyout_new',0)-c.get('buyout_mat',0)
checks['2026-11_monthly']={'on_net':c.get('on_net'),'expected_on':835,'other_term_incl_buyout':term_all,'expected_other_term':-5490,
                           'term_reverse_7d14d':c.get('term_net'),'buyout_net':c.get('buyout_new',0)-c.get('buyout_mat',0),
                           'match':c.get('on_net')==835 and term_all==-5490}
checks['mlf']={x['month']:x['mlf_net'] for x in mlf_rows if x['mlf_net']!=0}
summary={'generated_for':'2026-01-01..2026-12-15','days':len(rows),'ops_parsed':len(all_ops),'duplicates_removed':len(dup),
         'issues':issues,'checks':checks,'latest5':rows[-5:],
         'ytd_net':sum(r['omo_net'] for r in rows),
         'latest_net':rows[-1]['omo_net'],
         'zero_op_days':len(zero_days)}
json.dump(summary,open(os.path.join(BASE,'omo_summary.json'),'w'),ensure_ascii=False,indent=1,default=str)
print(json.dumps({k:summary[k] for k in ['days','ops_parsed','duplicates_removed','ytd_net','latest_net','checks']},ensure_ascii=False,indent=1,default=str))
print('issues',len(issues)); print(issues[:10])
print('latest5',json.dumps(rows[-5:],ensure_ascii=False,indent=1))
