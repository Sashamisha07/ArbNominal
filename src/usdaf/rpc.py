"""Cached JSON-RPC helper for USDaf research. READ-ONLY (eth_call/getLogs/getBlock/receipts only)."""
import json, time, hashlib, os, threading, requests, pandas as pd
from Crypto.Hash import keccak
RAW = '/home/user/data/usdaf/raw'
RPCS = ['https://gateway.tenderly.co/public/mainnet', 'https://eth.drpc.org',
        'https://eth-mainnet.public.blastapi.io', 'https://rpc.mevblocker.io']
ALLOWED = {'eth_call', 'eth_getLogs', 'eth_getBlockByNumber', 'eth_getTransactionReceipt',
           'eth_getTransactionByHash', 'eth_blockNumber', 'eth_getBalance', 'eth_getCode',
           'eth_getStorageAt', 'debug_traceTransaction', 'trace_transaction'}
_lock = threading.Lock()
_cache = {}
_dirty = {}
SUFFIX = os.environ.get('RPC_CACHE_SUFFIX', '')
def _path(ns): return f'{RAW}/{ns}{SUFFIX}.parquet'
def _load(ns):
    if ns not in _cache:
        d = {}
        if os.path.exists(_path(ns)):
            df = pd.read_parquet(_path(ns)); d = dict(zip(df.k, df.v))
        _cache[ns] = d; _dirty[ns] = 0
    return _cache[ns]
def flush(ns=None):
    with _lock:
        for n in ([ns] if ns else list(_cache)):
            if _dirty.get(n):
                d = _cache[n]
                pd.DataFrame({'k': list(d), 'v': list(d.values())}).to_parquet(_path(n) + '.tmp')
                os.replace(_path(n) + '.tmp', _path(n)); _dirty[n] = 0
def rpc(method, params, ns='misc', cache=True, rpcs=None, tries=14):
    assert method in ALLOWED, method
    key = hashlib.sha1(json.dumps([method, params], sort_keys=True).encode()).hexdigest()
    with _lock: d = _load(ns)
    if cache and key in d: return json.loads(d[key])
    rpcs = rpcs or RPCS; err = None
    import random
    off = random.randrange(len(rpcs))
    for t in range(tries):
        url = rpcs[(t + off) % len(rpcs)]
        try:
            r = requests.post(url, json={'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}, timeout=60).json()
            if 'error' in r:
                err = r['error']; msg = str(err).lower()
                retry = any(k in msg for k in ('rate', 'limit', 'upgrade', 'timeout', 'too many', 'temporar', 'unavailable', 'busy', 'internal', 'header not found', 'missing trie', 'capacity', 'exceeded', '429', 'compute units', 'try again')) and 'gas' not in msg
                code = str(err.get('code') if isinstance(err, dict) else '')
                retry = (retry or code in ('429', '-32005', '15') or (code in ('-32603', '-32000') and 'revert' not in msg and 'gas' not in msg))
                if method == 'eth_call' and not retry:
                    res = {'error': err}; break
                if method == 'eth_getLogs' and ('range' in msg or 'limit' in msg or 'too many' in msg or 'exceed' in msg):
                    raise RangeErr(str(err))
                time.sleep(min(20, 0.7 * (t + 1))); continue
            res = {'result': r['result']}; break
        except RangeErr: raise
        except Exception as e:
            err = e; time.sleep(min(20, 0.7 * (t + 1)))
    else:
        raise RuntimeError(f'{method} failed: {err}')
    if cache:
        with _lock:
            d[key] = json.dumps(res); _dirty[ns] += 1
        if _dirty[ns] >= 200: flush(ns)
    return res
class RangeErr(Exception): pass
def sel(s): return keccak.new(digest_bits=256, data=s.encode()).hexdigest()[:8]
def topic(s): return '0x' + keccak.new(digest_bits=256, data=s.encode()).hexdigest()
def w(x):
    if isinstance(x, str): return x.lower().replace('0x', '').zfill(64)
    if x < 0: x += 1 << 256
    return hex(x)[2:].zfill(64)
def call(to, sig, args=(), block='latest', ns='calls', frm=None, raw=False):
    data = '0x' + sel(sig) + ''.join(w(a) for a in args)
    tx = {'to': to, 'data': data}
    if frm: tx['from'] = frm
    b = block if isinstance(block, str) else hex(block)
    r = rpc('eth_call', [tx, b], ns=ns)
    if raw: return r
    return r.get('result')
def words(h):
    h = h[2:]; return [int(h[i:i+64], 16) for i in range(0, len(h), 64)]
def u(h):
    return int(h, 16) if h and h != '0x' else None
def addr(h): return '0x' + h[-40:]
def latest(): return int(rpc('eth_blockNumber', [], cache=False)['result'], 16)
def block(n): return rpc('eth_getBlockByNumber', [hex(n), False], ns='blocks')['result']
def receipt(h): return rpc('eth_getTransactionReceipt', [h], ns='receipts')['result']
def tx(h): return rpc('eth_getTransactionByHash', [h], ns='txs')['result']
def logs(address, topics, a, b, ns='logs', step=50000):
    out = []; s = a
    while s <= b:
        e = min(b, s + step - 1)
        try:
            r = rpc('eth_getLogs', [{'address': address, 'topics': topics, 'fromBlock': hex(s), 'toBlock': hex(e)}], ns=ns)
            if 'result' not in r: raise RangeErr(str(r))
            out += r['result']; s = e + 1
        except (RangeErr, RuntimeError):
            if step <= 500: raise
            step //= 4
    return out
