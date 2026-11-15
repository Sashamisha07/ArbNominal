"""Unwind-factor grid: every 1800 blocks (~6h), weighted (by unbacked shares) ratio of realisable USD per collateral vs redemption-price value.
Used to tighten screening (U_f(t)). Output raw/ugrid.parquet"""
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from model import *
from fetch_logs import START, END
def job(b):
    try:
        s = snapshot(b); R = unwind_rates(s, b, ref_usd=(300.0, 300.0))
        rp = {d['sym']: d['rprice'] for d in s['br']}; w = {d['sym']: d['unbacked'] / s['U'] for d in s['br'] if d['redeemable'] and d['unbacked'] > 0}
        uf = sum(w[k] * (R[k][0][1] or 0) / rp[k] for k in w)
        return dict(block=b, ts=s['ts'], U_f=uf, baseFee=s['baseFee'], eth=s['eth'], S=s['S'], U=s['U'], gas_usd=gas_usd(s),
                    **{f'w_{k}': v for k, v in w.items()}, **{f'u_{k}': (R[k][0][1] or 0) / rp[k] for k in w})
    except Exception as e:
        return dict(block=b, err=str(e)[:200])
if __name__ == '__main__':
    bl = list(range(START, END + 1, 1800)) + [END]
    with ThreadPoolExecutor(6) as ex: res = list(ex.map(job, bl))
    flush(); G = pd.DataFrame(res); G.to_parquet('/home/user/data/usdaf/raw/ugrid.parquet')
    print(G.describe().T.to_string())
