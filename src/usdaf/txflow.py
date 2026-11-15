"""Print ERC20 Transfer flows of a tx (from receipt)."""
import sys
from rpc import *
TR = topic('Transfer(address,address,uint256)')
_sym = {}
def symdec(a):
    if a not in _sym:
        r = call(a, 'symbol()')
        try:
            b = bytes.fromhex(r[2:]); n = int.from_bytes(b[32:64], 'big'); s = b[64:64+n].decode() if len(b) > 64 else b.rstrip(b'\0').decode()
        except Exception: s = a[:10]
        d = u(call(a, 'decimals()')) or 18
        _sym[a] = (s, d)
    return _sym[a]
def flows(h):
    rc = receipt(h); out = []
    for l in rc['logs']:
        if l['topics'][0] == TR and len(l['topics']) == 3:
            s, d = symdec(l['address'])
            out.append((int(l['logIndex'], 16), s, addr(l['topics'][1]), addr(l['topics'][2]), int(l['data'], 16) / 10**d, l['address']))
    return rc, out
if __name__ == '__main__':
    for h in sys.argv[1:]:
        rc, f = flows(h); print(h, rc['from'], rc['to'])
        for x in f: print('  ', x[0], x[1], x[2][:12], '->', x[3][:12], round(x[4], 6))
    flush()
