"""Per-branch USDaf state at a block (read-only eth_calls)."""
import sys, json
from rpc import *
CR = '0x33d68055cd54061991b2e98b9ab326ffce4d60fe'; TOK = '0x9cf12ccd6020b6888e4d4c4e4c7aca33c1eb91f8'
def sym(a, B='latest'):
    r = call(a, 'symbol()', block=B)
    try:
        b = bytes.fromhex(r[2:]); n = int.from_bytes(b[32:64], 'big'); return b[64:64+n].decode()
    except Exception: return '?'
_static = {}
def static():
    if not _static:
        n = u(call(CR, 'totalCollaterals()'))
        for i in range(n):
            tm = addr(call(CR, 'getTroveManager(uint256)', [i])); ct = addr(call(CR, 'getToken(uint256)', [i]))
            _static[i] = dict(i=i, tm=tm, coll=ct, sym=sym(ct), sp=addr(call(tm, 'stabilityPool()')))
    return _static
def branches_light(B):
    """per-block minimum: unbacked, price, redeemable, debt."""
    out = []
    for i, st in static().items():
        r = words(call(st['tm'], 'getUnbackedPortionPriceAndRedeemability()', block=B))
        d = dict(st, unbacked=r[0] / 1e18, price=r[1] / 1e18, redeemable=bool(r[2]))
        d['debt'] = u(call(st['tm'], 'getEntireBranchDebt()', block=B)) / 1e18 if d['unbacked'] == 0 else None
        out.append(d)
    return out
def branches(B):
    out = []
    n = u(call(CR, 'totalCollaterals()', block=B))
    for i in range(n):
        tm = addr(call(CR, 'getTroveManager(uint256)', [i], block=B)); ct = addr(call(CR, 'getToken(uint256)', [i], block=B))
        r = words(call(tm, 'getUnbackedPortionPriceAndRedeemability()', block=B))
        sp = addr(call(tm, 'stabilityPool()', block=B)); bo = addr(call(tm, 'borrowerOperations()', block=B))
        st = addr(call(tm, 'sortedTroves()', block=B))
        d = dict(i=i, tm=tm, coll=ct, sym=sym(ct, B), dec=u(call(ct, 'decimals()', block=B)), sp=sp, bo=bo, sorted=st,
                 unbacked=r[0]/1e18, price=r[1]/1e18, redeemable=bool(r[2]),
                 debt=u(call(tm, 'getEntireBranchDebt()', block=B))/1e18,
                 spdep=u(call(sp, 'getTotalBoldDeposits()', block=B))/1e18,
                 shutdown=u(call(tm, 'shutdownTime()', block=B)),
                 zombie=u(call(tm, 'lastZombieTroveId()', block=B)),
                 ntroves=u(call(st, 'getSize()', block=B)),
                 coll_bal=None)
        ap = call(bo, 'activePool()', block=B)
        if ap: 
            d['activePool'] = addr(ap)
            d['coll_bal'] = u(call(d['activePool'], 'getCollBalance()', block=B)) / 10**18
        for k in ('CCR()', 'SCR()', 'MCR()'):
            v = call(bo, k, block=B); d[k[:-2]] = u(v)/1e18 if v else None
        if d['coll_bal'] is not None and d['debt']:
            d['TCR_approx_activepool'] = d['coll_bal'] * d['price'] / d['debt']
        out.append(d)
    return out
if __name__ == '__main__':
    B = int(sys.argv[1]) if len(sys.argv) > 1 else latest()
    print('block', B, 'supply', u(call(TOK, 'totalSupply()', block=B))/1e18, 'baseRate', u(call(CR, 'baseRate()', block=B))/1e18)
    for d in branches(B): print(json.dumps(d))
    flush()
