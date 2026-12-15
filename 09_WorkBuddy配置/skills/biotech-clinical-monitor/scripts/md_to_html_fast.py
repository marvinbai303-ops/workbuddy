# [biotech-clinical-monitor 参考实现] MD→HTML 快速转换
# 来源：2026-05-12-task-2 实战工作区迁移；日期/路径类硬编码需按部署环境调整。

# -*- coding: utf-8 -*-
"""
md_to_html_fast.py —— 把监控报告 md 转成「秒开」的单文件 HTML。

设计要点（均由 2026-08-30 Chromium 实测驱动，见 perf_audit / bench_run）：
  1. 表格数据不进初始 DOM，改为内嵌 JSON，展开时才建 DOM（初始节点 6053 → ~260）
  2. 章节默认折叠，只有被展开的章节参与布局（强制布局 1139ms → ~5ms）
  3. 大表格分页，单页 40 行，把单次渲染的布局量钉死在上限内
  4. 表格保持 table-layout:auto + 横向滚动容器，避免 fixed+break-word 的断行惩罚（实测反而更慢）
  5. 超长单元格（>200 字符）折叠显示，避免单个巨cell 撑爆布局
  6. 全局检索走 JSON，可穿透折叠内容定位（弥补 DOM 懒渲染丢失的 Ctrl+F）
  7. 零外部依赖：CSS/JS/数据全内联，单文件可离线打开

用法： python md_to_html_fast.py <input.md> <output.html>
"""
import re, sys, json, html, os

LONG_CELL = 200      # 超过该长度的单元格折叠显示
PAGE_SIZE = 40       # 表格单页行数


def inline(s):
    """行内 markdown → HTML（仅转义 + 粗体 + 代码 + <br>）"""
    s = html.escape(s, quote=False)
    s = s.replace("&lt;br&gt;", "<br>")
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    return s


def parse_md(path):
    lines = open(path, encoding="utf-8").read().split("\n")
    doc, i, n = [], 0, len(lines)
    while i < n:
        l = lines[i]
        if l.startswith("|"):
            blk = []
            while i < n and lines[i].startswith("|"):
                blk.append(lines[i]); i += 1
            if len(blk) < 2:
                continue
            cols = [c.strip() for c in blk[0].split("|")[1:-1]]
            rows = []
            for r in blk[2:]:
                cells = [c.strip() for c in r.split("|")[1:-1]]
                while len(cells) < len(cols):
                    cells.append("")
                rows.append([inline(c) for c in cells])
            doc.append({"t": "table", "cols": [inline(c) for c in cols], "rows": rows})
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", l)
        if m:
            doc.append({"t": "h", "lv": len(m.group(1)), "x": inline(m.group(2))})
            i += 1; continue
        if not l.strip():
            i += 1; continue
        if l.startswith(">"):
            buf = []
            while i < n and lines[i].startswith(">"):
                buf.append(lines[i].lstrip("> ").rstrip()); i += 1
            doc.append({"t": "quote", "x": inline("<br>".join(buf))}); continue
        if re.match(r"^[-*]\s+", l):
            items = []
            while i < n and re.match(r"^[-*]\s+", lines[i]):
                items.append(inline(lines[i][2:])); i += 1
            doc.append({"t": "ul", "x": items}); continue
        doc.append({"t": "p", "x": inline(l)})
        i += 1
    return doc


CSS = """
:root{--bg:#12151a;--bg2:#181c22;--bg3:#1f242c;--line:#2b323c;--tx:#d7dde5;--tx2:#8b97a6;
--acc:#2ec4a6;--acc2:#1f9e88;--warn:#e0a33e;--hot:#e05252;--blue:#5aa9e6}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{background:var(--bg);color:var(--tx);font:14px/1.65 -apple-system,'Segoe UI','Microsoft YaHei',sans-serif}
a{color:var(--blue)}
header{position:sticky;top:0;z-index:50;background:linear-gradient(180deg,#151920,#12151a);
border-bottom:1px solid var(--line);padding:12px 18px}
.hd-top{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
h1.title{font-size:17px;margin:0;color:var(--acc);font-weight:600;letter-spacing:.3px}
.meta{color:var(--tx2);font-size:12px}
.hd-bar{display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;align-items:center}
input#q{flex:1;min-width:220px;background:var(--bg3);border:1px solid var(--line);color:var(--tx);
border-radius:6px;padding:7px 11px;font-size:13px;outline:none}
input#q:focus{border-color:var(--acc)}
button.btn{background:var(--bg3);border:1px solid var(--line);color:var(--tx);border-radius:6px;
padding:7px 12px;font-size:12px;cursor:pointer}
button.btn:hover{border-color:var(--acc);color:var(--acc)}
.stat{font-size:12px;color:var(--tx2)}
main{padding:14px 18px 60px;max-width:1680px;margin:0 auto}
details.sec{border:1px solid var(--line);border-radius:8px;margin:10px 0;background:var(--bg2);overflow:hidden}
details.sec>summary{cursor:pointer;padding:11px 14px;background:var(--bg3);font-weight:600;font-size:14px;
list-style:none;display:flex;align-items:center;gap:8px;user-select:none}
details.sec>summary::-webkit-details-marker{display:none}
details.sec>summary::before{content:'▸';color:var(--acc);font-size:12px;transition:transform .15s}
details.sec[open]>summary::before{transform:rotate(90deg)}
details.sec>summary:hover{background:#252b34}
.sec-body{padding:6px 14px 14px}
h3,h4,h5{color:var(--acc);margin:16px 0 6px;font-size:14px}
h4{color:var(--tx);font-size:13px}
p{margin:8px 0}
blockquote{margin:8px 0;padding:8px 12px;border-left:3px solid var(--acc2);background:#1a1f27;
color:var(--tx2);font-size:13px;border-radius:0 6px 6px 0}
ul{margin:8px 0;padding-left:22px}
li{margin:3px 0}
code{background:#252b34;padding:1px 5px;border-radius:3px;font-size:12px;color:#e6c07b}
.tw{overflow-x:auto;border:1px solid var(--line);border-radius:6px;margin:10px 0;background:#151920}
table{border-collapse:separate;border-spacing:0;width:max-content;min-width:100%;font-size:12.5px}
th,td{border-bottom:1px solid var(--line);border-right:1px solid var(--line);padding:6px 9px;
text-align:left;vertical-align:top;white-space:normal}
th{background:#1e242d;color:var(--acc);position:sticky;top:0;font-weight:600;white-space:nowrap;z-index:2}
tbody tr:nth-child(even){background:#151a21}
tbody tr:hover{background:#1d252f}
td.long{max-width:520px}
.cell-clamp{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.more{color:var(--blue);cursor:pointer;font-size:11px;display:inline-block;margin-top:3px}
.pager{display:flex;gap:8px;align-items:center;padding:6px 10px;border-top:1px solid var(--line);
font-size:12px;color:var(--tx2);background:#171c24;flex-wrap:wrap}
.ph{padding:18px;color:var(--tx2);font-size:12.5px}
mark{background:#5a4a12;color:#ffd866;padding:0 2px;border-radius:2px}
tr.hit>td{background:#2a2f1c!important}
#results{position:fixed;right:16px;top:64px;width:420px;max-height:70vh;overflow:auto;background:var(--bg2);
border:1px solid var(--acc2);border-radius:8px;padding:10px;z-index:60;font-size:12.5px;display:none;
box-shadow:0 8px 30px rgba(0,0,0,.5)}
#results h4{margin:0 0 8px;color:var(--acc)}
.ritem{padding:6px 8px;border-bottom:1px solid var(--line);cursor:pointer;border-radius:4px}
.ritem:hover{background:#232a33}
.rnct{color:var(--acc);font-weight:600}
tr.hot-row>td{background:rgba(224,82,82,.14);box-shadow:inset 3px 0 0 var(--hot)}
tr.hot-row.hit>td{background:rgba(224,82,82,.28)}
.rctx{color:var(--tx2);font-size:11.5px;display:block;margin-top:2px}
footer{padding:16px 18px;color:var(--tx2);font-size:11.5px;border-top:1px solid var(--line);text-align:center}
"""

JS = r"""
var PAY = JSON.parse(document.getElementById('payload').textContent);
var LONG = 200, PAGE = 40;
var esc = s => String(s).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
var TBL_EL = {};   // doc 下标 -> 表格容器
var TBL_SEC = {};  // doc 下标 -> 所属 details

/* ---------- 表格渲染（懒 + 分页 + 命中高亮） ---------- */
function renderTable(tbl, query){
  var wrap = document.createElement('div'); wrap.className='tw';
  if(!tbl.rows.length){ wrap.innerHTML='<div class="ph">（空表）</div>'; return wrap; }
  var total = tbl.rows.length, page = 0, pages = Math.ceil(total/PAGE);
  var box = document.createElement('div'); wrap.appendChild(box);
  var pager = document.createElement('div'); pager.className='pager'; wrap.appendChild(pager);
  var hitRows = null;
  if(query){
    var q = query.toLowerCase();
    hitRows = tbl.rows.map(r => r.join(' ').toLowerCase().indexOf(q) >= 0);
    var first = hitRows.indexOf(true);
    if(first >= 0) page = Math.floor(first/PAGE);
  }
  function rebuild(){ wrap.__rebuild(query); }
  wrap.__rebuild = function(nq){
    query = nq || null; hitRows = null;
    if(query){ var qq=query.toLowerCase();
      hitRows = tbl.rows.map(r => r.join(' ').toLowerCase().indexOf(qq) >= 0); }
    draw();
  };
  function draw(){
    if(hitRows){ var f=hitRows.indexOf(true); page = f>=0?Math.floor(f/PAGE):page; }
    var start = page*PAGE, end = Math.min(total, start+PAGE);
    var h = '<table><thead><tr>';
    tbl.cols.forEach(c => h += '<th>'+c+'</th>');
    h += '</tr></thead><tbody>';
    for(var i=start;i<end;i++){
      var isHot = tbl.rows[i].join(' ').indexOf('\u{1F534}') >= 0;   /* 🔴 当期变更行高亮 */
      var cls = [];
      if(hitRows && hitRows[i]) cls.push('hit');
      if(isHot) cls.push('hot-row');
      h += '<tr'+(cls.length?' class="'+cls.join(' ')+'"':'')+'>';
      tbl.rows[i].forEach(function(c){
        var plain = c.replace(/<[^>]+>/g,'');
        if(plain.length > LONG){
          h += '<td class="long"><div class="cell-clamp">'+c+'</div>'
             + '<span class="more">展开全文（'+plain.length+' 字）</span></td>';
        } else h += '<td>'+c+'</td>';
      });
      h += '</tr>';
    }
    h += '</tbody></table>';
    box.innerHTML = h;
    box.querySelectorAll('.more').forEach(function(b){
      b.onclick = function(){ var d=b.previousElementSibling;
        b.textContent = d.classList.toggle('cell-clamp') ? '展开全文' : '收起'; };
    });
    var info = '第 '+(start+1)+'–'+end+' 行 / 共 '+total+' 行';
    if(hitRows) info += '　命中 '+hitRows.filter(Boolean).length+' 行';
    pager.innerHTML = '';
    var sp = document.createElement('span'); sp.textContent = info; pager.appendChild(sp);
    var mk = (label, fn, dis) => { var b=document.createElement('button'); b.className='btn';
      b.textContent=label; b.disabled=!!dis; b.onclick=fn; pager.appendChild(b); };
    mk('首页', ()=>{page=0;draw();}, page===0);
    mk('上一页', ()=>{page--;draw();}, page===0);
    mk('下一页', ()=>{page++;draw();}, page>=pages-1);
    mk('末页', ()=>{page=pages-1;draw();}, page>=pages-1);
  }
  draw();
  return wrap;
}

/* ---------- 分节骨架 ---------- */
var main = document.getElementById('app');
var curBody = null, secCount = 0;
function newSec(title){
  var d = document.createElement('details'); d.className='sec';
  var s = document.createElement('summary'); s.innerHTML = title;
  var b = document.createElement('div'); b.className='sec-body';
  b._tables = [];
  d.appendChild(s); d.appendChild(b);
  d.addEventListener('toggle', function(){ if(d.open) materialize(b); });
  main.appendChild(d); curBody = b; secCount++; return b;
}
function materialize(body){
  if(body._built) return; body._built = true;
  body._tables.forEach(function(pair){
    var ph = pair[0], tbl = pair[1], di = pair[2];
    var w = renderTable(tbl, body._q);
    TBL_EL[di] = w; TBL_SEC[di] = body.parentElement;
    ph.replaceWith(w);
  });
}
function put(b, di){
  if(b.t==='h'){ var e=document.createElement('h'+Math.min(b.lv+1,6)); e.innerHTML=b.x; curBody.appendChild(e); return; }
  if(b.t==='p'){ var p=document.createElement('p'); p.innerHTML=b.x; curBody.appendChild(p); return; }
  if(b.t==='quote'){ var q=document.createElement('blockquote'); q.innerHTML=b.x; curBody.appendChild(q); return; }
  if(b.t==='ul'){ var u=document.createElement('ul');
    b.x.forEach(i=>{var li=document.createElement('li');li.innerHTML=i;u.appendChild(li);}); curBody.appendChild(u); return; }
  if(b.t==='table'){
    var ph=document.createElement('div'); ph.className='ph';
    ph.textContent='表格 '+b.rows.length+' 行 × '+b.cols.length+' 列 —— 展开本节后加载';
    curBody.appendChild(ph); curBody._tables.push([ph,b,di]);
    TBL_SEC[di] = curBody.parentElement;   // 建占位时即登记所属章节（否则折叠中的表无法跳转定位）
    return;
  }
}

var title='', meta=[];
PAY.doc.forEach(function(b,idx){
  if(idx===0 && b.t==='h'){ title=b.x; return; }
  if(idx>0 && idx<4 && b.t==='p'){ meta.push(b.x); return; }
  if(b.t==='h' && (b.lv===2 || (b.lv===1 && idx>0))){ newSec(b.x); return; }
  if(!curBody) newSec('概览');
  put(b, idx);
});
document.getElementById('title').textContent = title.replace(/<[^>]+>/g,'');
document.getElementById('meta').innerHTML = meta.join('　·　');
/* 首屏：展开概览 + 第一个真正含表格的章节（保证首屏有内容，同时初始 DOM 仍极小） */
var opened = 0;
document.querySelectorAll('details.sec').forEach(function(d){
  var body = d.querySelector('.sec-body');
  if(opened === 0){ d.open = true; materialize(body); opened = 1; return; }
  if(opened === 1 && body._tables.length){ d.open = true; materialize(body); opened = 2; }
});

/* ---------- 全部展开：逐帧渲染，避免长任务阻塞 ---------- */
document.getElementById('all').onclick = function(){
  var open = this.dataset.open !== '1';
  var list = [].slice.call(document.querySelectorAll('details.sec'));
  this.dataset.open = open ? '1':'0'; this.textContent = open ? '全部收起' : '全部展开';
  if(!open){ list.forEach(function(d){ d.open=false; }); return; }
  var i = 0;
  (function step(){
    if(i >= list.length) return;
    var d = list[i++];
    d.open = true; materialize(d.querySelector('.sec-body'));
    // 用 setTimeout 而非 requestAnimationFrame：rAF 在无头/后台标签页不推进帧，会导致渲染中断
    setTimeout(step, 0);                   // 每帧一节，界面不冻结
  })();
};

/* ---------- 全局检索（穿透折叠内容） ---------- */
var qEl = document.getElementById('q'), resEl = document.getElementById('results'), timer=null;
function jumpTo(di, q){
  var body = TBL_SEC[di] ? TBL_SEC[di].querySelector('.sec-body') : null;
  var sec = TBL_SEC[di];
  if(sec){ sec.open = true; materialize(body); }
  var w = TBL_EL[di];
  if(w){ if(q) w.__rebuild(q); w.scrollIntoView({behavior:'smooth', block:'center'}); }
}
qEl.addEventListener('input', function(){
  clearTimeout(timer);
  timer = setTimeout(function(){
    var q = qEl.value.trim().toLowerCase();
    if(q.length < 2){ resEl.style.display='none'; return; }
    var out=[], LIMIT=200;
    PAY.doc.forEach(function(b,bi){
      if(b.t!=='table' || out.length>=LIMIT) return;
      b.rows.forEach(function(r,ri){
        if(out.length>=LIMIT) return;
        if(r.join(' ').toLowerCase().indexOf(q)<0) return;
        var nct=(r.find(function(c){return /NCT\d{8}/.test(c);})||r.find(function(c){return /\d{4}-\d{6}-\d{2}-\d{2}/.test(c);})||r[1]||'').replace(/<[^>]+>/g,'').trim();
        var ctx=r.join(' | ').replace(/<[^>]+>/g,'');
        var p=ctx.toLowerCase().indexOf(q);
        out.push({bi:bi,nct:nct,ctx:ctx.substring(Math.max(0,p-50), p+140)});
      });
    });
    resEl.innerHTML='<h4>命中 '+out.length+' 条'+(out.length>=LIMIT?'（仅显示前 '+LIMIT+'）':'')+'</h4>';
    if(!out.length){ resEl.innerHTML+='<div class="ritem">无匹配</div>'; }
    out.forEach(function(h){
      var d=document.createElement('div'); d.className='ritem';
      d.innerHTML='<span class="rnct">'+esc(h.nct)+'</span><span class="rctx">…'+esc(h.ctx)+'…</span>';
      d.onclick=function(){ jumpTo(h.bi, qEl.value.trim()); resEl.style.display='none'; };
      resEl.appendChild(d);
    });
    resEl.style.display='block';
  }, 180);
});
document.addEventListener('click', function(e){
  if(!resEl.contains(e.target) && e.target!==qEl) resEl.style.display='none';
});
"""


def main():
    src, out = sys.argv[1], sys.argv[2]
    doc = parse_md(src)
    payload = {"doc": doc}
    pj = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    ntab = sum(1 for b in doc if b["t"] == "table")
    nrow = sum(len(b["rows"]) for b in doc if b["t"] == "table")
    page = ("<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>临床试验监控 · 快速报告</title><style>%s</style></head><body>"
            "<header><div class='hd-top'><h1 class='title' id='title'></h1>"
            "<span class='meta' id='meta'></span></div>"
            "<div class='hd-bar'><input id='q' placeholder='全局检索：NCT / 药物 / 适应症 / 申办方（穿透折叠内容）'>"
            "<button class='btn' id='all'>全部展开</button>"
            "<span class='stat' id='stat'>%d 张表 · %d 行 · 懒加载</span></div></header>"
            "<main id='app'></main><div id='results'></div>"
            "<footer>单文件离线报告 · 表格按需渲染 · 生成自 %s</footer>"
            "<script id='payload' type='application/json'>%s</script>"
            "<script>%s</script></body></html>") % (
        CSS, ntab, nrow, os.path.basename(src), pj, JS)
    open(out, "w", encoding="utf-8", newline="").write(page)
    kb = os.path.getsize(out) / 1024
    print("✓ %s  (%.0f KB, 表 %d 张 / 行 %d / 块 %d)" % (out, kb, ntab, nrow, len(doc)))


if __name__ == "__main__":
    main()
