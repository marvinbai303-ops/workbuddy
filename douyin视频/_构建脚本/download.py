"""下载三个抖音视频的最高画质源（分段并发 + 多候选回退 + 轨道校验）。"""
import json, os, sys, time, urllib.request, concurrent.futures

BASE = os.path.dirname(os.path.abspath(__file__))
META = '/tmp/dy_meta.json'
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
    'Referer': 'https://www.douyin.com/',
    'Accept': '*/*',
}

NAMES = {
    '7717230771656520035': '资金追踪系统研究1',
    '7717655169476126799': '资金追踪系统研究2',
    '7717917507579132066': '资金追踪系统研究3',
}

def check_mp4(path):
    with open(path, 'rb') as f:
        data = f.read(1024 * 1024)
    ftyp = data[4:8] == b'ftyp'
    handlers = []
    i = 0
    while True:
        i = data.find(b'hdlr', i + 1)
        if i < 0 or len(handlers) > 12:
            break
        handlers.append(data[i + 12:i + 16].decode('latin1', 'ignore'))
    return ftyp, ('vide' in handlers), ('soun' in handlers)

def total_size(url):
    req = urllib.request.Request(url, headers={**HEADERS, 'Range': 'bytes=0-0'})
    with urllib.request.urlopen(req, timeout=30) as r:
        cr = r.headers.get('Content-Range', '')
        if '/' in cr:
            return int(cr.split('/')[-1])
        return int(r.headers.get('Content-Length', 0))

def fetch_seg(args):
    url, start, end, path = args
    req = urllib.request.Request(url, headers={**HEADERS, 'Range': f'bytes={start}-{end}'})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180) as r, open(path, 'wb') as f:
                while True:
                    b = r.read(512 * 1024)
                    if not b:
                        break
                    f.write(b)
            return os.path.getsize(path)
        except Exception as e:
            last = e
            time.sleep(1)
    raise last

def download_one(vid, meta, segs=8):
    target = os.path.join(BASE, f"{NAMES[vid]}.mp4")
    if os.path.exists(target):
        ft, hv, ha = check_mp4(target)
        if ft and hv and ha and os.path.getsize(target) > 500000:
            print(f"[{vid}] SKIP exists {os.path.getsize(target)}", flush=True)
            return target
    errors = []
    for c in meta['candidates']:
        url = c['url']
        try:
            total = total_size(url)
            if not total:
                raise ValueError('no length')
            print(f"[{vid}] TRY {c['tag']} {url.split('/')[2]} total={total/1e6:.1f}MB", flush=True)
            step = total // segs
            ranges = []
            for i in range(segs):
                s = i * step
                e = total - 1 if i == segs - 1 else (i + 1) * step - 1
                ranges.append((url, s, e, f'/tmp/_dyseg_{vid}_{i}'))
            t0 = time.time()
            with concurrent.futures.ThreadPoolExecutor(max_workers=segs) as ex:
                sizes = list(ex.map(fetch_seg, ranges))
            if sum(sizes) != total:
                raise ValueError(f'size mismatch {sum(sizes)}/{total}')
            tmp = target + '.part'
            with open(tmp, 'wb') as out:
                for _, _, _, p in ranges:
                    with open(p, 'rb') as f:
                        while True:
                            b = f.read(4 * 1024 * 1024)
                            if not b:
                                break
                            out.write(b)
                    os.remove(p)
            ft, hv, ha = check_mp4(tmp)
            if not (ft and hv and ha):
                raise ValueError(f'bad tracks ft={ft} video={hv} audio={ha}')
            os.replace(tmp, target)
            print(f"[{vid}] DONE {os.path.getsize(target)} bytes  {round(time.time()-t0,1)}s  video+audio OK", flush=True)
            return target
        except Exception as e:
            errors.append(f"{c['tag']}@{url.split('/')[2]}: {str(e)[:80]}")
            print(f"[{vid}]   fail: {str(e)[:100]}", flush=True)
            for i in range(segs):
                p = f'/tmp/_dyseg_{vid}_{i}'
                if os.path.exists(p):
                    os.remove(p)
            tmp = target + '.part'
            if os.path.exists(tmp):
                os.remove(tmp)
    print(f"[{vid}] ALL FAILED: {errors[:4]}", flush=True)
    return None

if __name__ == '__main__':
    meta = json.load(open(META))
    results = {}
    for vid in NAMES:
        results[vid] = download_one(vid, meta[vid])
    json.dump(results, open(os.path.join(BASE, 'download_result.json'), 'w'), ensure_ascii=False, indent=1)
    print('DONE all')
