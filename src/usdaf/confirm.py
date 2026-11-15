"""Step 1.3-1.5: confirm candidate segments with the full on-chain model; build episodes.
For each candidate segment: full eval at segment end (most decayed baseRate, max profit within the segment).
If profitable: find first profitable block analytically (only baseRate decay varies inside a segment; curves/unwind fixed),
then re-evaluate fully at that start block. Consecutive profitable segments are merged into one episode; episode profit = max."""
import sys, json, math
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
from model import *
SEG = '/home/user/data/usdaf/raw/segments.parquet'
def evaluate(b):
    s = snapshot(b); cur = buy_curves(b); R = unwind_rates(s, b)
    p, info = optimize(s, cur, R)
    return s, cur, R, p, info
def seg_job(seg):
    e = int(seg['seg_end'])
    try:
        s, cur, R, p, info = evaluate(e)
    except Exception as ex:
        return dict(seg_start=seg['seg_start'], seg_end=e, error=str(ex)[:200])
    out = dict(seg_start=int(seg['seg_start']), seg_end=e, profit_end=p, x_end=info['x'], rate_end=info['rate'], cost_end=info['cost'],
               value_end=info['value'], gas_end=info['gas'], split_end=json.dumps({k: round(v, 2) for k, v in info['split'].items()}),
               decayed_end=s['decayed'], ts_end=s['ts'], eth=s['eth'], baseFee_end=s['baseFee'], U=s['U'], S=s['S'])
    if p > 0:
        # analytic start: walk back in time with same curves/unwind, larger decayed baseRate
        b0 = int(seg['seg_start']); ts0 = int(block(b0)['timestamp'], 16)
        lo, hi = b0, e
        def prof_at(bb):
            t = ts0 + (s['ts'] - ts0) * (bb - b0) / max(1, e - b0)
            s2 = dict(s); s2['decayed'] = s['baseRate'] * DECAY ** ((t - s['lastFeeOp']) // 60)
            return optimize(s2, cur, R)[0]
        if prof_at(lo) > 0: start = lo
        else:
            while hi - lo > 1:
                m = (lo + hi) // 2
                if prof_at(m) > 0: hi = m
                else: lo = m
            start = hi
        try:
            s2, _, _, p2, i2 = evaluate(start)
            out.update(start_block=start, profit_start=p2, x_start=i2['x'])
        except Exception as ex:
            out.update(start_block=start, profit_start=np.nan, err_start=str(ex)[:200])
    return out
def main(limit=None):
    S = pd.read_parquet(SEG); C = S[S.candidate2].copy()
    if limit: C = C.head(limit)
    print('candidates', len(C), flush=True)
    res = []
    with ThreadPoolExecutor(8) as ex:
        for i, r in enumerate(ex.map(seg_job, C.to_dict('records'))):
            res.append(r)
            if i % 25 == 0:
                print(i, r.get('profit_end'), flush=True); flush(); pd.DataFrame(res).to_parquet('/home/user/data/usdaf/raw/confirm_partial.parquet')
    flush()
    R = pd.DataFrame(res); R.to_parquet('/home/user/data/usdaf/raw/confirm.parquet')
    print(R.profit_end.describe())
if __name__ == '__main__': main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
