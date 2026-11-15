"""Step 1.1 screening: piecewise-constant best buy price (after each pool event) vs fee threshold with analytic baseRate decay.
Output: data/usdaf/raw/segments.parquet"""
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
from rpc import *
from quotes import *
from fetch_logs import START, END, CR, V4SWAP
DECAY = 0.998076443575628800; FLOOR = 0.005
OPT_UNWIND = 1.003   # optimistic unwind factor vs oracle (best seen +0.17% tBTC, BOLD could trade >1); gas ignored in screening
REF = 100.0
BRU = topic('BaseRateUpdated(uint256)'); LFO = topic('LastFeeOpTimeUpdated(uint256)')
def pool_prices(df):
    rows = []
    v = df[(df.tag == 'v4_usdt') & (df.topics.str.startswith(V4SWAP))]
    for _, r in v.iterrows():
        sq = words(r.data)[2]; p = (sq / 2**96) ** 2 * 1e12   # USDT per USDaf (token1/token0 adj. decimals 18->6)
        rows.append(dict(block=r.block, venue='v4_USDT', px=p / (1 - 0.0005)))
    jobs = []
    for tag, venue in [('curve_4pool', 'curve4_USDC'), ('curve_frxusd', 'curvefrx_USDT>frxUSD'), ('curve_scrvusd', 'curvescrv_USDC>crvUSD>scrvUSD')]:
        for b in sorted(df[df.tag == tag].block.unique()): jobs.append((b, venue))
    def q(j):
        b, venue = j
        if venue == 'curve4_USDC': o = dy(C4, 1, 2, REF, 6, 18, b)
        elif venue == 'curvefrx_USDT>frxUSD':
            f = dy(C_FRX_USDT, 1, 0, REF, 6, 18, b); o = dy(CFRX, 1, 0, f, 18, 18, b) if f else None
        else:
            c = dy(C_USDC_CRVUSD, 0, 1, REF, 6, 18, b); r = call(SCRVUSD, 'previewDeposit(uint256)', [int(c * 1e18)], block=b) if c else None
            sc = u(r) / 1e18 if r and len(r) >= 66 else None; o = dy(CSCRV, 0, 1, sc, 18, 18, b) if sc else None
        return dict(block=b, venue=venue, px=REF / o if o else np.nan)
    with ThreadPoolExecutor(8) as ex: rows += list(ex.map(q, jobs))
    flush()
    return pd.DataFrame(rows)
def initial_px(b):
    out = {}
    for venue in ['curve4_USDC', 'v4_USDT', 'curvefrx_USDT>frxUSD', 'curvescrv_USDC>crvUSD>scrvUSD']:
        o = buy_venues(b, REF)[venue]; out[venue] = REF / o if o else np.nan
    return out
def main():
    df = pd.read_parquet('/home/user/data/usdaf/raw/logs.parquet'); df['t0'] = df.topics.str.split('|').str[0]
    px = pool_prices(df).sort_values('block')
    init = initial_px(START - 1)
    br0 = u(call(CR, 'baseRate()', block=START - 1)) / 1e18; lf0 = u(call(CR, 'lastFeeOperationTime()', block=START - 1))
    # timestamps: anchors from block headers at event blocks (fetch all distinct event blocks + START/END)
    evb = sorted(set(df.block.unique()) | {START, END})
    with ThreadPoolExecutor(8) as ex: ts = dict(zip(evb, [int(block(b)['timestamp'], 16) for b in ex.map(lambda b: b, evb)]))
    flush()
    ab = np.array(evb); at = np.array([ts[b] for b in evb])
    tsf = lambda b: float(np.interp(b, ab, at))
    # CR state timeline
    cr = df[df.tag == 'cr'].sort_values(['block', 'li'])
    crst = {}
    for _, r in cr.iterrows():
        st = crst.setdefault(r.block, {})
        if r.t0 == BRU: st['baseRate'] = int(r.data, 16) / 1e18
        if r.t0 == LFO: st['lastFeeOp'] = int(r.data, 16)
    # segment boundaries: every event block (any tag)
    bounds = sorted(set(df.block.unique()) | {START}); bounds = [b for b in bounds if START <= b <= END]
    cur = dict(init); pxg = {b: g for b, g in px.groupby('block')}
    baseRate, lastFeeOp = br0, lf0; segs = []
    for k, b in enumerate(bounds):
        if b in pxg:
            for _, r in pxg[b].iterrows():
                if not np.isnan(r.px): cur[r.venue] = r.px
        if b in crst:
            baseRate = crst[b].get('baseRate', baseRate); lastFeeOp = crst[b].get('lastFeeOp', lastFeeOp)
        e = (bounds[k + 1] - 1) if k + 1 < len(bounds) else END
        best_v = min(cur, key=lambda v: cur[v] if not np.isnan(cur[v]) else 9); best = cur[best_v]
        t_end = tsf(e); t_start = tsf(b)
        dec_end = baseRate * DECAY ** ((t_end - lastFeeOp) // 60)
        dec_start = baseRate * DECAY ** ((t_start - lastFeeOp) // 60)
        thr_end = (1 - FLOOR - dec_end) * OPT_UNWIND
        segs.append(dict(seg_start=b, seg_end=e, best_venue=best_v, best_px=best, baseRate=baseRate, lastFeeOp=lastFeeOp,
                         t_start=t_start, t_end=t_end, rate_dec_start=FLOOR + dec_start, rate_dec_end=FLOOR + dec_end,
                         thr_end=thr_end, candidate=best < thr_end, **{f'px_{v}': cur[v] for v in cur}))
    S = pd.DataFrame(segs); S.to_parquet('/home/user/data/usdaf/raw/segments.parquet')
    print(len(S), 'segments;', S.candidate.sum(), 'candidates; blocks covered by candidates', (S[S.candidate].seg_end - S[S.candidate].seg_start + 1).sum())
    print(S[['best_px', 'rate_dec_end']].describe().to_string())
if __name__ == '__main__': main()
