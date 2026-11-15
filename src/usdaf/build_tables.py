"""Build episodes.csv, redemptions.csv, redeemers.csv + top-10 verification; prints summary used in docs/usdaf.md"""
import json
import numpy as np, pandas as pd
from model import *
D = '/home/user/data/usdaf'
CRA = '0x33d68055cd54061991b2e98b9ab326ffce4d60fe'
C = pd.read_parquet(f'{D}/raw/confirm.parquet').sort_values('seg_start')
Sg = pd.read_parquet(f'{D}/raw/segments.parquet')
P = pd.read_parquet(f'{D}/raw/redemptions_pnl.parquet').sort_values(['block', 'txindex'])
L = pd.read_parquet(f'{D}/raw/logs.parquet')
days = (Sg.t_end.max() - Sg.t_start.min()) / 86400; months = days / 30.4375
prof = C[C.profit_end > 0].copy()
# merge into episodes
eps = []; cur = None
for _, r in prof.iterrows():
    st = int(r.start_block)
    if cur is not None and st == int(r.seg_start) and int(r.seg_start) == cur['end'] + 1:
        cur['end'] = int(r.seg_end); cur['segs'] += 1
        if r.profit_end > cur['profit']: cur.update(profit=r.profit_end, max_block=int(r.seg_end), x=r.x_end, rate=r.rate_end, split=r.split_end)
    else:
        if cur: eps.append(cur)
        cur = dict(start=st, end=int(r.seg_end), segs=1, profit=r.profit_end, max_block=int(r.seg_end), x=r.x_end, rate=r.rate_end,
                   split=r.split_end, profit_start=r.get('profit_start'))
if cur: eps.append(cur)
E = pd.DataFrame(eps)
if len(E):
    # capture: redemption tx within [start, end+1]
    rb = P[['block', 'tx', 'frm', 'to', 'atomic', 'pnl_balance', 'pnl_flows']].copy()
    cap = []
    for _, e in E.iterrows():
        m = rb[(rb.block >= e.start) & (rb.block <= e.end + 1)]
        cap.append(dict(captured=len(m) > 0, capture_block=m.block.min() if len(m) else np.nan, capture_tx=m.tx.iloc[0] if len(m) else '',
                        capture_bot=(m.to.iloc[0] if m.to.iloc[0] != CRA else m.frm.iloc[0]) if len(m) else '',
                        n_redemptions=len(m)))
    E = pd.concat([E, pd.DataFrame(cap)], axis=1)
    E['delay_blocks'] = E.capture_block - E.start
    E['ts_start'] = [int(block(int(b))['timestamp'], 16) for b in E.start]
    E['date'] = pd.to_datetime(E.ts_start, unit='s').dt.strftime('%Y-%m-%d %H:%M')
    E['len_blocks'] = E.end - E.start + 1
# map each redemption to the segment it closes (segment containing block-1) and whether confirmed profitable
Cc = C.set_index('seg_end')
def seg_of(b):
    s = Sg[(Sg.seg_start <= b - 1) & (Sg.seg_end >= b - 1)]
    return s.iloc[0] if len(s) else None
rows = []
for _, r in P.iterrows():
    s = seg_of(int(r.block)); pe = np.nan; cand = False
    if s is not None:
        cand = bool(s.candidate2)
        if int(s.seg_end) in Cc.index: pe = Cc.loc[int(s.seg_end)].profit_end
    rows.append(dict(prev_seg_candidate=cand, model_profit_prev_block=pe))
P = pd.concat([P.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
P['bot'] = np.where(P.to == CRA, P.frm, P.to)
cols = ['tx', 'block', 'ts', 'txindex', 'frm', 'to', 'bot', 'atomic', 'usdaf_bought', 'attempted', 'actual', 'rate', 'baseRate_after',
        'ysyBOLD_coll', 'sUSDS_coll', 'sfrxUSD_coll', 'scrvUSD_coll', 'tBTC_coll', 'WBTC18_coll', 'gasUsed', 'baseFee', 'egp', 'prio_gwei', 'gas_usd',
        'coinbase_eth', 'coinbase_usd', 'gross_flows', 'pnl_flows', 'pnl_balance', 'unknown_tokens', 'same_block_dup', 'eth_usd',
        'prev_seg_candidate', 'model_profit_prev_block']
P[cols].to_csv(f'{D}/redemptions.csv', index=False)
G = P.groupby('bot').agg(n_tx=('tx', 'size'), n_eoa=('frm', 'nunique'), eoas=('frm', lambda s: '|'.join(sorted(set(s)))), atomic_share=('atomic', 'mean'),
                         usdaf_redeemed=('actual', 'sum'), gross_flows=('gross_flows', 'sum'), gas_usd=('gas_usd', 'sum'), coinbase_usd=('coinbase_usd', 'sum'),
                         pnl_flows=('pnl_flows', 'sum'), pnl_balance=('pnl_balance', 'sum'), median_prio_gwei=('prio_gwei', 'median'),
                         first=('block', 'min'), last=('block', 'max')).sort_values('n_tx', ascending=False)
G['share_tx'] = G.n_tx / G.n_tx.sum(); G['share_pnl_balance_pos'] = G.pnl_balance.clip(lower=0) / G.pnl_balance.clip(lower=0).sum()
G['share_gross'] = G.gross_flows.clip(lower=0) / G.gross_flows.clip(lower=0).sum()
G.to_csv(f'{D}/redeemers.csv')
# top-10 verification
ver = []
if len(E):
    for i, e in E.sort_values('profit', ascending=False).head(10).iterrows():
        b = int(e.max_block)
        s = snapshot(b); cur = buy_curves(b); R = unwind_rates(s, b); p, info = optimize(s, cur, R); v = verify(s, info, b)
        nb = L[(L.block > b - 3) & (L.block <= b + 3)]
        ver.append(dict(idx=i, profit_model=p, profit_direct=v['profit_direct'], rate_contract=v['rate_contract'], x_verify=info['x'],
                        neighbour_events=';'.join(f"{t}@{bb}" for t, bb in nb.groupby(['tag', 'block']).size().index)))
    V = pd.DataFrame(ver).set_index('idx'); E = E.join(V)
E.to_csv(f'{D}/episodes.csv', index=False)
print('days', days, 'months', months, 'confirmed segs', len(C), 'profitable segs', len(prof), 'errors', C.get('error', pd.Series(dtype=str)).notna().sum())
if len(E):
    print('episodes', len(E), 'per month', len(E) / months, 'profit sum', E.profit.sum(), 'per month', E.profit.sum() / months)
    print('quantiles', E.profit.quantile([0, .1, .25, .5, .75, .9, 1]).round(3).to_dict())
    print('captured share', E.captured.mean(), 'profit-weighted', E[E.captured].profit.sum() / E.profit.sum(), 'delay median', E.delay_blocks.median(),
          'delay dist', E.delay_blocks.describe().to_dict())
    print(E.groupby('capture_bot').agg(n=('profit', 'size'), p=('profit', 'sum')).sort_values('p', ascending=False).head(8))
    print(E.sort_values('profit', ascending=False).head(10)[['date', 'start', 'end', 'max_block', 'profit', 'x', 'rate', 'split', 'captured', 'delay_blocks', 'capture_bot', 'profit_direct', 'neighbour_events']].to_string())
print('redemptions in candidate segs', P.prev_seg_candidate.mean(), 'with model profit>0 on prev block', (P.model_profit_prev_block > 0).sum(), 'evaluated', P.model_profit_prev_block.notna().sum())
print('model profit prev block quantiles', P.model_profit_prev_block.quantile([.1, .5, .9]).to_dict())
flush()
