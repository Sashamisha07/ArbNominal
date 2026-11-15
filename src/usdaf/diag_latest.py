"""Task A: diagnosis at latest block."""
import json, sys
from model import *
B = int(sys.argv[1]) if len(sys.argv) > 1 else 26415389
s = snapshot(B)
print('block', B, 'ts', s['ts'], 'supply', round(s['S'], 2), 'baseRate', s['baseRate'], 'decayed', s['decayed'], 'hours since lastFeeOp', (s['ts'] - s['lastFeeOp']) / 3600,
      'ETH', s['eth'], 'baseFee gwei', s['baseFee'], 'gas$', round(gas_usd(s), 3))
print('total unbacked (redeemable)', round(s['U'], 2))
for d in s['br']:
    print(f"  {d['sym']:8s} debt={d['debt']:10.2f} SP={d['spdep']:9.2f} unbacked={d['unbacked']:10.2f} share={d['unbacked']/s['U']:.3%} redeemable={d['redeemable']} "
          f"price={d['price']:.6f} rprice={d['rprice']:.6f} TCR~{d.get('TCR_approx_activepool', 0):.3f} SCR={d['SCR']} shutdown={d['shutdown']} troves={d['ntroves']}")
print('fee schedule (contract getRedemptionRateForRedeemedAmount):')
for x in [1, 100, 200, 300, 500, 1000, 2000, 5000, 10000, 50000]:
    print(f'  x={x:6d}  rate={u(call(CR, "getRedemptionRateForRedeemedAmount(uint256)", [x * 10**18], block=B)) / 1e18:.4%}  analytic={fee_rate(s, x):.4%}')
cur = buy_curves(B)
print('buy curves (USD in -> USDaf out, effective USD/USDaf):')
for k, c in cur.items(): print('  ', k, [(int(a), round(a / b, 5)) for a, b in c[1:]])
R = unwind_rates(s, B)
print('unwind unit values (USD per collateral unit) vs redemption price:')
for k, pts in R.items():
    rp = [d['rprice'] for d in s['br'] if d['sym'] == k][0]
    print('  ', k, [(round(q, 6), round(r, 6) if r else None, f'{(r / rp - 1):+.3%}' if r else None, rt) for q, r, rt in pts])
p, info = optimize(s, cur, R)
print('OPTIMUM profit $', round(p, 4), json.dumps({k: (round(v, 5) if isinstance(v, float) else v) for k, v in info.items()}, default=str))
v = verify(s, info, B); print('direct verification', v)
print('profit vs x:')
for x in [50, 100, 200, 300, 400, 600, 800, 1000, 1500, 2000]:
    pp, ii = profit(s, cur, R, x); print(f'  x={x:5d} profit=${pp:8.3f} rate={ii["rate"]:.4%} cost={ii["cost"]:.2f} value={ii["value"]:.2f}')
flush()
