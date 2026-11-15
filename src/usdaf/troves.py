"""List all troves per branch at a block: status, debt, coll, ICR (at fetchPrice), interest rate."""
import sys
from rpc import *
from state import branches
def troves(B):
    out = []
    for d in branches(B):
        tm = d['tm']; n = u(call(tm, 'getTroveIdsCount()', block=B))
        for k in range(n):
            tid = u(call(tm, 'getTroveFromTroveIdsArray(uint256)', [k], block=B))
            status = u(call(tm, 'getTroveStatus(uint256)', [tid], block=B))
            ld = words(call(tm, 'getLatestTroveData(uint256)', [tid], block=B))
            debt, coll, ir = ld[0] / 1e18, ld[1] / 1e18, ld[6] / 1e18
            out.append(dict(branch=d['sym'], status=status, debt=debt, coll=coll, icr=coll * d['price'] / debt if debt else None, rate=ir))
    return out
if __name__ == '__main__':
    B = int(sys.argv[1])
    for r in sorted(troves(B), key=lambda r: (r['branch'], r['rate'])): print(r)
    flush()
