#!/usr/bin/env python3
"""Parallel range downloader for a single HTTP(S) URL."""
import os, sys, time, threading, urllib.request, queue

URL = sys.argv[1]
OUT = sys.argv[2]
TOTAL = int(sys.argv[3])
CONNS = int(sys.argv[4]) if len(sys.argv) > 4 else 32
CHUNK = int(sys.argv[5]) if len(sys.argv) > 5 else 2 * 1024 * 1024
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"

# preallocate
with open(OUT, "wb") as f:
    f.truncate(TOTAL)

chunks = queue.Queue()
for s in range(0, TOTAL, CHUNK):
    e = min(s + CHUNK, TOTAL) - 1
    chunks.put((s, e))

done = 0
lock = threading.Lock()
fd = os.open(OUT, os.O_WRONLY)


def fetch(s, e):
    for attempt in range(6):
        try:
            req = urllib.request.Request(URL, headers={
                "User-Agent": UA, "Range": f"bytes={s}-{e}", "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=60) as r:
                buf = r.read()
            if len(buf) == e - s + 1:
                return buf
        except Exception as ex:
            time.sleep(1 + attempt)
    return None


def worker():
    global done
    while True:
        try:
            s, e = chunks.get_nowait()
        except queue.Empty:
            return
        buf = fetch(s, e)
        if buf is None:
            print(f"FAILED chunk {s}-{e}", flush=True)
            with lock:
                failed.append((s, e))
            continue
        os.pwrite(fd, buf, s)
        with lock:
            done += len(buf)
            if done % (20 * 1024 * 1024) < CHUNK or done == TOTAL:
                el = time.time() - t0
                print(f"{done/1e6:.1f}/{TOTAL/1e6:.1f} MB  {done/el/1024:.0f} KB/s", flush=True)


failed = []
t0 = time.time()
threads = [threading.Thread(target=worker, daemon=True) for _ in range(CONNS)]
for t in threads:
    t.start()
for t in threads:
    t.join()
os.close(fd)
print(f"finished: {done}/{TOTAL} failed_chunks={len(failed)} elapsed={time.time()-t0:.0f}s")
sys.exit(0 if done == TOTAL and not failed else 1)
