"""Sensitivity: priority fee 0 (bots' median) instead of 0.05 gwei. Upper-bound style: shift confirmed segment profits by the gas difference,
merge contiguous profitable segments, episode profit = max. Segments not confirmed (screen ub<=0 with 0.05 gwei) are not re-screened -> lower bound on count."""
import pandas as pd
C = pd.read_parquet('/home/user/data/usdaf/raw/confirm.parquet').sort_values('seg_start')
C['p0'] = C.profit_end + 2.8e6 * 0.05e-9 * C.eth
eps = []; cur = None
for _, r in C[C.p0 > 0].iterrows():
    if cur and int(r.seg_start) == cur['end'] + 1: cur['end'] = int(r.seg_end); cur['p'] = max(cur['p'], r.p0)
    else:
        if cur: eps.append(cur)
        cur = dict(start=int(r.seg_start), end=int(r.seg_end), p=r.p0)
if cur: eps.append(cur)
E = pd.DataFrame(eps); m = 90 / 30.4375
print('episodes', len(E), 'per month', len(E) / m, 'sum', E.p.sum(), 'per month', E.p.sum() / m, 'median', E.p.median(), 'max', E.p.max())
