#!/usr/bin/env python3
"""X/Twitter 原帖级取数脚本（通过公开的 fxtwitter 镜像接口）。

设计原则：任何网络/解析错误都不让脚本崩溃。每个账号、每条帖子都单独记录状态，
接口失败的对象会被标记为 failed，交给上层流程走媒体检索兜底。

子命令：
  timeline  按账号拉取时间线，筛出时间窗内帖子，并给出每个账号的覆盖状态
  status    按帖子 ID 拉取单帖详情（用于核验媒体检索得到的帖子）；接口失败时退回 ID 解码时间
  decode    仅用帖子 ID 解码发布时间（离线、不联网，永不失败）

时间参数一律按北京时间（UTC+8）输入，格式 "YYYY-MM-DD HH:MM"。
"""
import argparse
import datetime as dt
import html
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

API = os.environ.get("X_FETCH_API", "https://api.fxtwitter.com").rstrip("/")  # 镜像更换域名时可用环境变量覆盖
UA = {"User-Agent": "Mozilla/5.0 (kol-daily-tracker)"}
BJ = dt.timezone(dt.timedelta(hours=8))
SNOWFLAKE_EPOCH_MS = 1288834974657


# ---------------- 基础工具 ----------------

def parse_bj(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=BJ)


def fmt(ts):
    """unix 秒 -> (北京时间字符串, UTC 字符串)"""
    t = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
    return t.astimezone(BJ).strftime("%Y-%m-%d %H:%M"), t.strftime("%Y-%m-%d %H:%M UTC")


def decode_id(status_id):
    """推文 ID（snowflake）-> unix 秒；ID 非法时返回 None"""
    try:
        return (((int(status_id) >> 22) + SNOWFLAKE_EPOCH_MS) / 1000.0)
    except (TypeError, ValueError):
        return None


def http_json(url, retries=3, pause=1.0):
    """带重试的 GET。成功返回 (dict, None)，失败返回 (None, 错误描述)。从不抛异常。"""
    last = "unknown"
    for i in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                return json.loads(r.read().decode("utf-8", "replace")), None
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
        except Exception as e:  # 超时、DNS、JSON 解析等
            last = f"{type(e).__name__}: {e}"[:160]
        time.sleep(pause * (2 ** i))  # 1s, 2s, 4s
    return None, last


def _name(v):
    """replying_to / reposted_by 等字段可能是字符串，也可能是对象"""
    if not v:
        return None
    if isinstance(v, dict):
        return v.get("screen_name") or v.get("name") or json.dumps(v, ensure_ascii=False)[:60]
    return str(v)


def normalize(t, owner=None):
    """把接口返回的一条帖子整理成固定字段"""
    ts = t.get("created_timestamp") or decode_id(t.get("id")) or 0
    bj, utc = fmt(ts)
    quote = t.get("quote") if isinstance(t.get("quote"), dict) else None
    reposted_by = _name(t.get("reposted_by"))
    replying_to = _name(t.get("replying_to"))
    author = (t.get("author") or {}).get("screen_name")
    if reposted_by:
        kind = "转推"  # 无评论纯转推：认同信号
    elif quote:
        kind = "引用"  # 带评论引用：明确立场
    elif replying_to and author and replying_to.lower() == author.lower():
        kind = "串帖续帖"  # 回复自己 = thread 的后续帖，不是与他人互动
    elif replying_to:
        kind = "回复"
    else:
        kind = "原创"
    raw = t.get("raw_text")
    text = raw.get("text") if isinstance(raw, dict) and raw.get("text") else (t.get("text") or "")
    text = html.unescape(text)  # 接口原文中 & < > 等为 HTML 实体
    rec = {
        "id": str(t.get("id")),
        "url": t.get("url"),
        "owner": owner or author,
        "author": author,
        "kind": kind,
        "time_bj": bj,
        "time_utc": utc,
        "ts": ts,
        "text": text,
        "likes": t.get("likes"),
        "views": t.get("views"),
        "replies": t.get("replies"),
        "reposts": t.get("reposts", t.get("retweets")),
        "quotes": t.get("quotes"),
        "replying_to": replying_to,
        "reposted_by": reposted_by,
        "is_note_tweet": t.get("is_note_tweet"),
    }
    if t.get("replying_to_status"):
        rec["replying_to_status"] = str(t.get("replying_to_status"))
    if quote:
        rec["quoted"] = {
            "url": quote.get("url"),
            "id": str(quote.get("id")) if quote.get("id") else None,
            "author": (quote.get("author") or {}).get("screen_name"),
            "text": html.unescape(quote.get("text") or "")[:600],
        }
    return rec


# ---------------- timeline ----------------

def load_handles(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            rows.append({"group": parts[0].strip(), "name": parts[1].strip(),
                         "handle": parts[2].strip().lstrip("@"),
                         "note": parts[3].strip() if len(parts) > 3 else ""})
    return rows


def fetch_timeline(handle, start_ts, end_ts, max_pages):
    """返回 (窗内帖子列表, 覆盖状态, 说明, 最近一条帖子时间)"""
    posts, cursor, oldest, newest = [], None, None, None
    err = None
    for page in range(max_pages):
        # 注意：该接口的 count 参数（无论取值）会触发上游 500，必须省略，默认每页 20 条
        url = f"{API}/2/profile/{urllib.parse.quote(handle)}/statuses"
        if cursor:
            url += "?cursor=" + urllib.parse.quote(cursor)
        data, err = http_json(url)
        if data is None:
            break
        results = data.get("results") or []
        for t in results:
            rec = normalize(t, owner=handle)
            # 转推条目的时间是被转原帖的时间，不代表本人最近活跃，不计入
            if rec["kind"] != "转推" and (newest is None or rec["ts"] > newest):
                newest = rec["ts"]
            if start_ts <= rec["ts"] <= end_ts:
                posts.append(rec)
        if results:
            oldest = normalize(results[-1])["ts"]  # 时间线倒序，末条最旧；置顶帖在首位，不影响判断
        c = data.get("cursor")
        cursor = c.get("bottom") if isinstance(c, dict) else None
        if not results or not cursor:
            return posts, "covered", "已拉到时间线末端", newest
        if oldest is not None and oldest < start_ts:
            return posts, "covered", f"已翻到窗口起点之前（{page + 1} 页）", newest
        time.sleep(1.0)
    if oldest is None:
        return posts, "failed", f"接口失败：{err}", newest
    if err:
        return posts, "partial", f"翻页中途失败（{err}），未覆盖到窗口起点", newest
    return posts, "partial", f"达到翻页上限 {max_pages} 页仍未覆盖到窗口起点", newest


def cmd_timeline(a):
    start_ts, end_ts = parse_bj(a.start).timestamp(), parse_bj(a.end).timestamp()
    try:
        handles = load_handles(a.handles)
    except Exception as e:
        print(f"[致命] 无法读取账号表 {a.handles}: {e}；全部账号请走媒体检索兜底。")
        handles = []
    if a.groups:
        keep = set(a.groups.split(","))
        handles = [h for h in handles if h["group"] in keep]

    def run_one(h):
        try:
            if a.pause > 0:  # 打散同时起跑的请求，降低被限流的概率
                time.sleep(random.uniform(0, a.pause))
            posts, status, note, newest = fetch_timeline(h["handle"], start_ts, end_ts, a.max_pages)
        except Exception as e:  # 理论上不会到这里，双保险
            posts, status, note, newest = [], "failed", f"脚本异常：{e}", None
        if status == "covered":
            status = "confirmed_posts" if posts else "confirmed_none"
        for p in posts:
            p["group"], p["name"] = h["group"], h["name"]
        cov = {**h, "status": status, "note": note, "count": len(posts),
               "latest_post_bj": fmt(newest)[0] if newest else None}
        return cov, posts

    def print_row(c):
        print(f"{c['group']} {c['name']:<22} @{c['handle']:<16} "
              f"{STATUS_CN.get(c['status'], c['status']):<14} 窗内{c['count']:>2}条  {c['note']}")

    def run_batch(hs):
        """并发跑一批账号。单点异常只影响该账号，不中断整批。"""
        out = {}
        if not hs:
            return out
        workers = max(1, min(a.concurrency, len(hs)))
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="kol") as ex:
            futs = {ex.submit(run_one, h): h for h in hs}
            for f in as_completed(futs):
                h = futs[f]
                try:
                    out[h["handle"]] = f.result()
                except Exception as e:  # run_one 内部已兜住，这里再兜一层
                    out[h["handle"]] = ({**h, "status": "failed", "note": f"脚本异常：{e}",
                                         "count": 0, "latest_post_bj": None}, [])
        return out

    print(f"并发拉取 {len(handles)} 个账号（并发数 {a.concurrency}）……")
    results = run_batch(handles)
    for h in handles:  # 按账号表顺序打印，避免并发输出交错
        if h["handle"] in results:
            print_row(results[h["handle"]][0])

    # 接口偶发 404/限流很常见：冷却后对失败与部分覆盖的账号再补跑，仍失败才交给兜底
    for rnd in range(a.retry_rounds):
        todo = [h for h in handles if results[h["handle"]][0]["status"] in ("failed", "partial")]
        if not todo:
            break
        print(f"\n第 {rnd + 1} 轮补跑 {len(todo)} 个账号（冷却 {a.cooldown:.0f} 秒）……")
        time.sleep(a.cooldown)
        retried = run_batch(todo)
        rank = {"confirmed_posts": 3, "confirmed_none": 3, "partial": 2, "failed": 1}
        for h in todo:
            cov, posts = retried[h["handle"]]
            old = results[h["handle"]]
            # 只在补跑结果更好时替换，避免把部分结果覆盖成失败
            if rank.get(cov["status"], 0) > rank.get(old[0]["status"], 0) or \
               (cov["status"] == old[0]["status"] and len(posts) > len(old[1])):
                cov["note"] += f"（第 {rnd + 1} 轮补跑成功）" if rank.get(cov["status"], 0) == 3 else ""
                results[h["handle"]] = (cov, posts)
                print_row(cov)

    coverage = [results[h["handle"]][0] for h in handles]
    all_posts = [p for h in handles for p in results[h["handle"]][1]]
    all_posts.sort(key=lambda p: p["ts"])

    # 补漏线索：名单内某账号时间线失败，但它的原帖被名单内其他人转推/引用时，可从这里反查到
    by_handle = {h["handle"].lower(): h for h in handles}
    bad = {c["handle"].lower() for c in coverage if c["status"] in ("failed", "partial")}
    leads, seen = [], set()
    for p in all_posts:
        cands = []
        if p["kind"] == "转推" and p.get("author"):
            cands.append((p["author"], p["url"], p["text"], p["time_bj"]))
        if p.get("quoted") and p["quoted"].get("author"):
            q = p["quoted"]
            cands.append((q["author"], q["url"], q["text"], None))
        for author, url, text, tbj in cands:
            if author and author.lower() in bad and url and url not in seen:
                seen.add(url)
                sid = url.rstrip("/").split("/")[-1]
                ts = decode_id(sid)
                leads.append({"handle": by_handle[author.lower()]["handle"], "url": url, "id": sid,
                              "time_bj": tbj or (fmt(ts)[0] if ts else None),
                              "in_window": bool(ts and start_ts <= ts <= end_ts),
                              "found_via": f"@{p['owner']} 的{p['kind']}", "text": (text or "")[:300]})
    out = {"window_bj": [a.start, a.end], "generated_at_bj": dt.datetime.now(BJ).strftime("%Y-%m-%d %H:%M"),
           "source": "api.fxtwitter.com（第三方公开镜像，非 X 官方接口）",
           "coverage": coverage, "posts": all_posts, "leads": leads,
           "known_limits": ["时间线不含回复他人的帖子（只含原创、引用、转推与自己串帖的续帖）",
                            "转推条目的时间是被转原帖的发布时间，转推动作本身的时间接口不提供"]}
    write_outputs(a.out, out, render_timeline_md(out))

    # 按组分片输出摘要。子任务只读自己那组的摘要，避免全量文件（上百条帖文）
    # 把它的上下文预算吃光，导致媒体检索没做。
    groups = []
    for c in coverage:
        if c["group"] not in groups:
            groups.append(c["group"])
    digests = []
    for g in groups:
        gcov = [c for c in coverage if c["group"] == g]
        gposts = [p for p in all_posts if p["group"] == g]
        prefix = f"{a.out}_{g}组摘要"
        try:
            write_outputs(prefix, {"group": g, "window_bj": [a.start, a.end],
                                   "coverage": gcov, "posts": gposts},
                          build_digest(g, gcov, gposts, a, a.digest_top))
            digests.append(os.path.abspath(prefix) + ".md")
        except Exception as e:  # 摘要失败不影响主流程
            print(f"[警告] {g} 组摘要生成失败：{e}")

    fails = [c for c in coverage if c["status"] in ("failed", "partial")]
    print(f"\n完成：{len(coverage)} 个账号，窗内帖子 {len(all_posts)} 条；需兜底 {len(fails)} 个："
          + (", ".join("@" + c["handle"] for c in fails) or "无"))
    if leads:
        print(f"补漏线索 {len(leads)} 条（失败账号的原帖经他人转推/引用被发现）")
    print(f"结果文件：{os.path.abspath(a.out)}.json / .md")
    if digests:
        print("分组摘要（给子任务读，不要读全量 md）：")
        for d in digests:
            print(f"  {d}")
    return out


def build_digest(group, cov, posts, a, top_full=12, snip=110):
    """把一组的取数结果压成摘要：高互动帖给全文，其余一行速览，转推合并去重。"""
    # 同一 ID 因被多人转推会重复出现。去重时：优先保留本人发布的原创/引用版本（类型才正确），
    # 并把「转推者」单独收集——不能把作者自己算成转推者。
    by_id, order = {}, []
    for p in posts:
        k = p.get("id")
        if not k:
            continue
        if k not in by_id:
            q = dict(p)
            q["reposters"] = [p.get("owner")] if p["kind"] == "转推" else []
            by_id[k] = q
            order.append(k)
        else:
            cur = by_id[k]
            if p["kind"] == "转推" and p.get("owner") not in cur["reposters"]:
                cur["reposters"].append(p.get("owner"))
            better = (cur["kind"] == "转推" and p["kind"] != "转推") or \
                     (cur["kind"] == p["kind"] and (p.get("likes") or 0) > (cur.get("likes") or 0))
            if better:
                reposters = cur["reposters"]
                if p["kind"] == "转推" and p.get("owner") not in reposters:
                    reposters.append(p.get("owner"))
                by_id[k] = dict(p)
                by_id[k]["reposters"] = reposters
    uniq = [by_id[k] for k in order]

    reposts = [p for p in uniq if p["kind"] == "转推"]
    others = [p for p in uniq if p["kind"] != "转推"]
    fulls = sorted(others, key=lambda x: -(x.get("likes") or 0))[:top_full]
    full_ids = {p["id"] for p in fulls}
    rest = [p for p in others if p["id"] not in full_ids]

    L = [f"# X 取数摘要 | {group} 组",
         "",
         f"- 时间窗（北京时间）：{a.start} ~ {a.end}",
         f"- 本组窗内：{len(uniq)} 条（去重后；原创/引用/串帖 {len(others)} 条，转推 {len(reposts)} 条）",
         "- 用法：先用本摘要定位哪些帖子值得展开，再去做媒体检索补「回复他人」与背景；"
         "不要据此认为某账号「没有其他发言」——时间线不含回复帖。",
         "", "## 账号状态", "",
         "| 人物 | 账号 | 状态 | 窗内条数 | 最近一条非转推帖 | 说明 |", "|---|---|---|---|---|---|"]
    for c in cov:
        L.append(f"| {c['name']} | @{c['handle']} | {STATUS_CN.get(c['status'], c['status'])} | "
                 f"{c['count']} | {c['latest_post_bj'] or '-'} | {c['note']} |")

    L += ["", f"## 高价值帖全文（按互动量前 {len(fulls)} 条，已合并重复转推）", ""]
    if not fulls:
        L.append("（无原创/引用帖）")
    for p in fulls:
        likes = p.get("likes") or 0
        views = p.get("views") or 0
        extra = ""
        if p.get("reposters"):
            extra = "；本组内另有 " + "、".join("@" + o for o in p["reposters"] if o) + " 转推"
        L.append(f"### {p['time_bj'][5:]} @{p['owner']} {p['kind']} | 赞 {likes:,} / 浏览 {views:,}{extra}")
        L.append(f"- ID `{p['id']}` | {p['url']}")
        L.append("")
        L.append("> " + (p.get("text") or "").replace("\n", "\n> "))
        q = p.get("quoted")
        if q:
            L.append(f">\n> 〔被引 @{q.get('author')}〕")
            L.append("> " + (q.get("text") or "").replace("\n", "\n> "))
        L.append("")

    L += ["", "## 其余帖文速览", "",
          "| 时间 | 账号 | 类型 | 赞/浏览 | ID | 原文摘要 |", "|---|---|---|---|---|---|"]
    if not rest:
        L.append("| - | - | - | - | - | （无） |")
    for p in sorted(rest, key=lambda x: x["ts"]):
        owner = p["owner"]
        txt = (p.get("text") or "").replace("\n", " ").replace("|", "/")[:snip]
        L.append(f"| {p['time_bj'][5:]} | @{owner} | {p['kind']} | "
                 f"{p.get('likes') or 0:,}/{p.get('views') or 0:,} | `{p['id']}` | {txt} |")

    if reposts:
        L += ["", "## 转推关系（认同信号，非本人原创；时间是被转原帖时间）", "",
              "| 转推者 | 原作者 | 原帖时间 | 原帖摘要 | ID |", "|---|---|---|---|---|"]
        for p in sorted(reposts, key=lambda x: x["ts"]):
            txt = (p.get("text") or "").replace("\n", " ").replace("|", "/")[:snip]
            who = "、".join("@" + o for o in (p.get("reposters") or [p["owner"]]) if o)
            L.append(f"| {who} | @{p.get('author') or '-'} | {p['time_bj'][5:]} | {txt} | `{p['id']}` |")
    return "\n".join(L)


STATUS_CN = {"confirmed_posts": "确认有发言", "confirmed_none": "确认无发言",
             "partial": "部分覆盖（需兜底）", "failed": "接口失败（需兜底）"}


def render_timeline_md(out):
    L = [f"# X 原帖级取数结果", "",
         f"- 时间窗（北京时间）：{out['window_bj'][0]} ~ {out['window_bj'][1]}",
         f"- 生成时间：{out['generated_at_bj']}",
         f"- 数据源：{out['source']}", "",
         "## 账号覆盖状态", "",
         "| 组 | 人物 | 账号 | 状态 | 窗内条数 | 最近一条非转推帖时间 | 说明 |",
         "|---|---|---|---|---|---|---|"]
    for c in out["coverage"]:
        L.append(f"| {c['group']} | {c['name']} | @{c['handle']} | {STATUS_CN.get(c['status'], c['status'])} | "
                 f"{c['count']} | {c['latest_post_bj'] or '-'} | {c['note']} |")
    L += ["", "## 接口已知局限", ""] + [f"- {x}" for x in out.get("known_limits", [])]
    L += ["", "## 补漏线索（失败账号的原帖，经名单内他人转推/引用发现）", ""]
    if not out.get("leads"):
        L.append("（无）")
    for d in out.get("leads", []):
        L.append(f"- @{d['handle']} | {d['time_bj']} 北京 | {'窗内' if d['in_window'] else '窗外'} | 经{d['found_via']}发现 | {d['url']}")
        L.append(f"  > {(d['text'] or '').replace(chr(10), ' ')[:200]}")
    L += ["", "## 窗内帖子（按时间顺序）", ""]
    if not out["posts"]:
        L.append("（无）")
    for p in out["posts"]:
        L.append(f"### {p['time_bj']} 北京 | {p['group']} {p['name']} @{p['owner']} | {p['kind']}")
        L.append(f"- 原帖：{p['url']}（{p['time_utc']}）")
        if p["kind"] == "转推":
            L.append(f"- 原作者：@{p['author']}（转推动作时间接口不提供，此处为原帖时间）")
        if p.get("replying_to") and p["kind"] == "回复":
            L.append(f"- 回复对象：@{p['replying_to']}")
        L.append(f"- 互动：赞 {p['likes']} / 浏览 {p['views']} / 回复 {p['replies']} / 转发 {p['reposts']} / 引用 {p['quotes']}")
        L.append("")
        L.append("> " + (p["text"] or "").replace("\n", "\n> "))
        if p.get("quoted"):
            q = p["quoted"]
            L.append(f">\n> 〔被引用 @{q['author']}：{q['url']}〕\n> " + (q["text"] or "").replace("\n", "\n> "))
        L.append("")
    return "\n".join(L)


# ---------------- status / decode ----------------

def cmd_status(a):
    ids = [i.strip() for i in a.ids.split(",") if i.strip()]
    start_ts = parse_bj(a.start).timestamp() if a.start else None
    end_ts = parse_bj(a.end).timestamp() if a.end else None
    rows = []
    for i in ids:
        data, err = http_json(f"{API}/i/status/{i}")
        tw = (data or {}).get("tweet") if data else None
        if tw:
            rec = normalize(tw)
            rec["verify"] = "api"
        else:
            ts = decode_id(i)
            bj, utc = fmt(ts) if ts else ("ID 非法", "-")
            rec = {"id": i, "url": None, "time_bj": bj, "time_utc": utc, "ts": ts,
                   "verify": f"decode_only（接口失败：{err}；仅能确认时间，原文与账号需另行核对）"}
        if start_ts is not None and rec.get("ts"):
            rec["in_window"] = start_ts <= rec["ts"] <= end_ts
        rows.append(rec)
        flag = "" if "in_window" not in rec else ("  窗内" if rec["in_window"] else "  窗外")
        print(f"{i}  {rec['time_bj']} 北京  {rec['verify'][:12]}{flag}  {(rec.get('text') or '')[:70]!r}")
        time.sleep(a.pause)
    # 被引用 / 被回复的原帖 ID：核验时常会暴露出子任务没拿到的正确 ID，列出来供补跑
    known = set(ids)
    new_ids = []
    for r in rows:
        for x in ((r.get("quoted") or {}).get("id"), r.get("replying_to_status")):
            if x and x not in known:
                known.add(x)
                new_ids.append(x)
    if a.out:
        write_outputs(a.out, {"rows": rows, "new_ids": new_ids}, render_status_md(rows, new_ids, a))
        print(f"结果文件：{os.path.abspath(a.out)}.json / .md")
    if new_ids:
        print("核验中新发现的关联帖子 ID（被引用/被回复的原帖），如与日报相关可再跑一次 status：")
        print("  " + ",".join(new_ids))


def render_status_md(rows, new_ids, a):
    L = ["# 帖子 ID 核验结果", ""]
    if a.start:
        L.append(f"- 时间窗（北京时间）：{a.start} ~ {a.end}")
    L += ["- verify=api：接口取到原文，可作 [原话]；verify=decode_only：只解码了时间，原文与账号需另行核对", "",
          "| 帖子 ID | 账号 | 类型 | 北京时间 | 窗内 | 核验方式 | 原文摘要 |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        win = {True: "是", False: "否"}.get(r.get("in_window"), "-")
        ver = "api" if r.get("verify") == "api" else "decode_only"
        txt = (r.get("text") or "").replace("\n", " ").replace("|", "/")[:80]
        L.append(f"| {r['id']} | @{r.get('author') or '-'} | {r.get('kind', '-')} | {r['time_bj']} | {win} | {ver} | {txt} |")
    L += ["", "## 核验中新发现的关联帖子 ID", "", (", ".join(new_ids) if new_ids else "（无）")]
    return "\n".join(L)


def cmd_decode(a):
    start_ts = parse_bj(a.start).timestamp() if a.start else None
    end_ts = parse_bj(a.end).timestamp() if a.end else None
    for i in [x.strip() for x in a.ids.split(",") if x.strip()]:
        ts = decode_id(i)
        if ts is None:
            print(f"{i}  ID 非法")
            continue
        bj, utc = fmt(ts)
        flag = "" if start_ts is None else ("  窗内" if start_ts <= ts <= end_ts else "  窗外")
        print(f"{i}  {bj} 北京 / {utc}{flag}")


def write_outputs(prefix, obj, md):
    try:
        os.makedirs(os.path.dirname(os.path.abspath(prefix)), exist_ok=True)
        with open(prefix + ".json", "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
        if md is not None:
            with open(prefix + ".md", "w", encoding="utf-8") as f:
                f.write(md)
    except Exception as e:
        print(f"[警告] 写文件失败：{e}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    t = sp.add_parser("timeline")
    t.add_argument("--handles", required=True)
    t.add_argument("--start", required=True)
    t.add_argument("--end", required=True)
    t.add_argument("--out", required=True, help="输出文件前缀（不含扩展名）")
    t.add_argument("--groups", help="只跑指定组，逗号分隔，如 A,B")
    t.add_argument("--max-pages", type=int, default=6)
    t.add_argument("--pause", type=float, default=0.6, help="每个账号起跑前的随机抖动上限（秒），用于打散并发请求")
    t.add_argument("--concurrency", type=int, default=4, help="并发拉取的账号数；镜像限流严重时可降到 2")
    t.add_argument("--retry-rounds", type=int, default=2, help="失败账号冷却后补跑轮数")
    t.add_argument("--cooldown", type=float, default=20.0, help="每轮补跑前的冷却秒数")
    t.add_argument("--digest-top", type=int, default=12, help="每组摘要中给全文的高互动帖条数")
    s = sp.add_parser("status")
    s.add_argument("--ids", required=True)
    s.add_argument("--start")
    s.add_argument("--end")
    s.add_argument("--out")
    s.add_argument("--pause", type=float, default=0.8)
    d = sp.add_parser("decode")
    d.add_argument("--ids", required=True)
    d.add_argument("--start")
    d.add_argument("--end")
    a = p.parse_args()
    try:
        {"timeline": cmd_timeline, "status": cmd_status, "decode": cmd_decode}[a.cmd](a)
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as e:
        # 兜底：脚本层面出现任何未预期错误，也只打印提示，退出码 0，不中断上层流程
        print(f"[脚本异常] {type(e).__name__}: {e}；请对相关账号/帖子改走媒体检索兜底。")
    sys.exit(0)


if __name__ == "__main__":
    main()
