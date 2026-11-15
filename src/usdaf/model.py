"""Atomic redemption-arb profit model at block B (historical eth_call).
Loop: flash-loan USDC/USDT (Morpho/Balancer fee 0) -> buy USDaf on best venue(s) -> CR.redeemCollateral(x)
-> collateral split pro-rata to redeemable branches' unbacked debt -> unwind each collateral to USDC/USDT -> repay.
Collateral amounts follow TroveManager code: coll_i = x_i / redemptionPrice_i * (1 - rate)."""
import math
import numpy as np
from rpc import *
from quotes import *
CR = '0x33d68055cd54061991b2e98b9ab326ffce4d60fe'
DECAY = 0.998076443575628800; FLOOR = 0.005
GAS_UNITS = 2_800_000      # median gasUsed of atomic bot redemption txs in the 90d sample (see redemptions.csv)
PRIO_GWEI = 0.05           # assumed priority fee
GRID = [25, 50, 100, 200, 300, 500, 800, 1500, 2500]   # USD in
PF_SLOT = 2
_pf = {}
def snapshot(B):
    from state import branches_light
    br = branches_light(B)
    for d in br:
        if d['tm'] not in _pf: _pf[d['tm']] = addr(rpc('eth_getStorageAt', [d['tm'], hex(PF_SLOT), 'latest'], ns='calls')['result'])
        if d['sym'] in ('tBTC', 'WBTC18'):   # stable-wrapper feeds return fetchPrice() for redemptions (verified source)
            r = call(_pf[d['tm']], 'fetchRedemptionPrice()', block=B)
            d['rprice'] = words(r)[0] / 1e18 if r and len(r) >= 66 else d['price']
        else: d['rprice'] = d['price']
    bk = block(B)
    s = dict(B=B, ts=int(bk['timestamp'], 16), baseFee=int(bk['baseFeePerGas'], 16) / 1e9,
             S=u(call(TOK_, 'totalSupply()', block=B)) / 1e18, baseRate=u(call(CR, 'baseRate()', block=B)) / 1e18,
             lastFeeOp=u(call(CR, 'lastFeeOperationTime()', block=B)), eth=eth_usd(B), br=br)
    s['decayed'] = s['baseRate'] * DECAY ** ((s['ts'] - s['lastFeeOp']) // 60)
    s['U'] = sum(d['unbacked'] for d in br if d['redeemable'])
    return s
TOK_ = '0x9cf12ccd6020b6888e4d4c4e4c7aca33c1eb91f8'
def fee_rate(s, x): return min(1.0, FLOOR + min(1.0, s['decayed'] + x / s['S']))
def coll_out(s, x):
    """returns effective x (truncated), rate, {sym: collateral qty}"""
    U = s['U']
    if U <= 0:  # all-zero unbacked fallback: pro-rata to branch debt
        brs = [(d, d['debt']) for d in s['br'] if d['redeemable']]; U = sum(w for _, w in brs)
    else:
        brs = [(d, d['unbacked']) for d in s['br'] if d['redeemable'] and d['unbacked'] > 0]
        x = min(x, U)
    r = fee_rate(s, x); out = {}
    for d, wgt in brs:
        xi = x * wgt / U
        out[d['sym']] = out.get(d['sym'], 0) + xi / d['rprice'] * (1 - r)
    return x, r, out
def buy_curves(B):
    c = {}
    for usd in GRID:
        for k, v in buy_venues(B, usd).items():
            c.setdefault(k, []).append((usd, v))
    cur = {}
    for k, pts in c.items():
        pts = [(0.0, 0.0)] + [(a, b) for a, b in pts if b]
        # keep monotone points only
        mono = [pts[0]]
        for a, b in pts[1:]:
            if b > mono[-1][1]: mono.append((a, b))
        cur[k] = np.array(mono)
    return cur
def usd_for(curve, x):
    """USD needed to obtain x USDaf on a venue (inverse interpolation); inf beyond grid"""
    if x > curve[-1, 1]: return math.inf
    return float(np.interp(x, curve[:, 1], curve[:, 0]))
def best_buy(curves, x, step=10.0):
    """greedy split across venues in increments (venues independent)."""
    n = max(1, int(math.ceil(x / step))); inc = x / n
    got = {k: 0.0 for k in curves}; cost = 0.0
    for _ in range(n):
        best, bc = None, math.inf
        for k, cv in curves.items():
            dc = usd_for(cv, got[k] + inc) - usd_for(cv, got[k])
            if dc < bc: best, bc = k, dc
        if best is None or bc == math.inf: return math.inf, got
        got[best] += inc; cost += bc
    return cost, {k: v for k, v in got.items() if v > 0}
def unwind_rates(s, B, ref_usd=(300.0, 3000.0)):
    """per-collateral USD-out per unit at two reference sizes -> linear interpolation of unit value."""
    R = {}
    for d in s['br']:
        if not (d['redeemable'] and d['unbacked'] > 0): continue
        pts = []
        for ref in ref_usd:
            q = ref * d['unbacked'] / max(s['U'], 1e-9) / d['rprice']
            v, route = unwind(d['sym'], q, B)
            pts.append((q, (v / q) if v else None, route))
        R[d['sym']] = pts
    return R
def unwind_value(R, sym, q):
    (q1, r1, _), (q2, r2, _) = R[sym]
    if r1 is None: return 0.0
    if r2 is None: r2 = r1
    r = r1 + (r2 - r1) * (q - q1) / (q2 - q1) if q2 != q1 else r1
    return q * r
def gas_usd(s): return GAS_UNITS * (s['baseFee'] + PRIO_GWEI) * 1e-9 * s['eth']
def profit(s, curves, R, x):
    xe, r, co = coll_out(s, x)
    cost, split = best_buy(curves, xe)
    val = sum(unwind_value(R, k, q) for k, q in co.items())
    return val - cost - gas_usd(s), dict(x=xe, rate=r, cost=cost, value=val, split=split, coll=co, gas=gas_usd(s))
def optimize(s, curves, R, lo=10, hi=2500):
    xs = np.unique(np.concatenate([np.geomspace(lo, hi, 10)]))
    vals = [profit(s, curves, R, x)[0] for x in xs]
    i = int(np.argmax(vals)); a = xs[max(0, i - 1)]; b = xs[min(len(xs) - 1, i + 1)]
    g = (math.sqrt(5) - 1) / 2
    for _ in range(14):
        c1 = b - g * (b - a); c2 = a + g * (b - a)
        if profit(s, curves, R, c1)[0] > profit(s, curves, R, c2)[0]: b = c2
        else: a = c1
    x = (a + b) / 2; p, info = profit(s, curves, R, x)
    if vals[i] > p: x = xs[i]; p, info = profit(s, curves, R, x)
    return p, info
def verify(s, info, B):
    """direct quotes at optimum: contract fee rate, exact buy on chosen venues, exact unwind."""
    x = info['x']
    rr = u(call(CR, 'getRedemptionRateForRedeemedAmount(uint256)', [int(x * 1e18)], block=B)) / 1e18
    _, _, co = coll_out(s, x)
    co = {k: q * (1 - rr) / (1 - info['rate']) for k, q in co.items()}
    cost = 0.0
    for k, amt in info['split'].items():
        # find USD giving amt via 2 secant steps
        cv = None; usd = amt
        for _ in range(3):
            got = buy_venues(B, usd)[k] or 0
            if got <= 0: break
            usd = usd * amt / got
        cost += usd
    val = 0.0; routes = {}
    for k, q in co.items():
        v, rt = unwind(k, q, B); val += v or 0; routes[k] = rt
    return dict(rate_contract=rr, cost_direct=cost, value_direct=val, profit_direct=val - cost - gas_usd(s), routes=routes)
