# -*- coding: utf-8 -*-
"""招商基金官网 ETF 申购/赎回清单接口客户端。

官网前端（/ws6/base-service.js）对 GET 请求做两段保护：
  1) 业务参数 JSON 用 SM4-ECB/PKCS7 加密（密钥 = SM3(secret) 前 16 个字符的 ASCII 字节），
     再经前端自定义的 hex->base64 变换作为 data 参数；
  2) 请求头携带 tk-trans-merchant-key 与 tk-trans-signature = SM3(secret=..data=..request_id=..encrypted=..)。
请求体中的 siteno / merchantId / request_id 由前端公共配置补齐（siteno=web、merchantId=0）。
"""
import json
import time
import uuid
import urllib.parse

import requests
from gmssl import sm3, sm4

SECRET = "d274d06273f96656442b0728316026a1"
MERCHANT_KEY = "thinkive"
BASE = "https://www.cmfchina.com/ws-business-server"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")
REFERER = "https://www.cmfchina.com/web/fundDetail/581080/index.html"

_S = requests.Session()
_S.headers.update({"User-Agent": UA, "Referer": REFERER})
_MIN_INTERVAL = 0.5          # seconds between HTTP calls
_last_call = [0.0]


def _sleep(sec):
    if sec > 0:
        time.sleep(sec)


def _hex_to_base64(s):
    """Port of the site's HexToBase64 helper (operates on the hex string as digit stream)."""
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    out, r, a = "", 0, 0
    for ch in s:
        c = ord(ch)
        if 65 <= c <= 90:
            u = c - 55
        elif 97 <= c <= 122:
            u = c - 87
        else:
            u = c - 48
        r = (r << 4) | u
        a += 4
        if a >= 6:
            a -= 6
            out += alphabet[r >> a]
            r &= ~(-1 << a)
    if a > 0:
        out += alphabet[r << (6 - a)]
    rem = len(out) % 4
    if rem:
        out += "=" * (4 - rem)
    return out


def _signed_request(path, params):
    payload = dict(params)
    payload["siteno"] = "web"
    payload["merchantId"] = "0"   # 注意：官网前端为字符串 "0"，数字类型会被网关拒绝（返回 data=null）
    payload["request_id"] = str(uuid.uuid4())
    key_hex = sm3.sm3_hash(list(SECRET.encode()))
    key = bytes(ord(c) for c in key_hex[:16])
    cipher = sm4.CryptSM4(padding_mode=sm4.PKCS7)
    cipher.set_key(key, sm4.SM4_ENCRYPT)
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    enc = _hex_to_base64(cipher.crypt_ecb(raw).hex())
    # 注：查询串中的 request_id 与前端类 Vs 一致，使用固定值；签名亦基于该值。
    rid = "01ab90a0d4ce45f3bb35b919099d9da1"
    sig = sm3.sm3_hash(list(f"secret={SECRET}data={enc}request_id={rid}encrypted=true".encode()))
    query = urllib.parse.urlencode({"data": enc, "request_id": rid, "encrypted": "true"})
    headers = {"tk-trans-merchant-key": MERCHANT_KEY, "tk-trans-signature": sig}
    return f"{BASE}{path}?{query}", headers


def _get(path, params, retries=5):
    last_err = None
    for attempt in range(retries):
        wait = _MIN_INTERVAL - (time.time() - _last_call[0])
        _sleep(wait)
        url, headers = _signed_request(path, params)
        try:
            r = _S.get(url, headers=headers, timeout=30)
            _last_call[0] = time.time()
            j = r.json()
            data = j.get("data")
            if j.get("code") == 0 and data not in (None, "", [], {}):
                return data
            last_err = RuntimeError(f"cmf {path} {params} -> code={j.get('code')} msg={j.get('msg')} data={'empty' if data in (None, '', []) else 'ok'}")
        except Exception as e:  # network / JSON error
            last_err = e
        # server returns code=0 with data=null under burst throttling -> back off and retry
        _sleep(2.0 * (attempt + 1))
    raise last_err


def _iso(date):
    """API 业务参数要求 YYYY-MM-DD（响应与查询串为 YYYYMMDD）。"""
    return f"{date[:4]}-{date[4:6]}-{date[6:8]}" if len(date) == 8 and "-" not in date else date


def get_sgshqd(code, date):
    """基本信息（现金差额、净值、最小申赎单位等）for a trading day (YYYYMMDD)."""
    return _get("/fund/getEtfSgshqd", {"tradeDate": _iso(date), "productCode": code, "isPreview": "0"})


def get_stock_list(code, date):
    """成分股清单 for a trading day (YYYYMMDD)."""
    data = _get("/fund/getEtfStockList", {"startDate": _iso(date), "productCode": code, "pageNum": 1,
                                          "pageSize": 10000000, "isPreview": ""})
    if isinstance(data, dict):
        return data.get("list") or []
    return data or []
