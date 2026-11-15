# Step 1 aggregation: episodes from stage-B block results. Episode = maximal run of consecutive *event blocks* (blocks where any buy-pool swap or CR event changed state) with net profit > 0.
import sys, json
from lib import *
from stage_b_run import candidates
def build(thr=0.0, col='cnt'):
    L=load_logs(); cand,Wp,Wn=candidates(L)
    A=pd.read_parquet(f'{RAW}/stage_a_all.parquet'); crb=L[L.address==CR].block.unique()
    ev=sorted(set(A.block)|set(crb))         # all event blocks (state-change points)
    R=pd.read_parquet(f'{RAW}/stage_b_results.parquet').set_index('block')
    def prof(b):
        if b not in R.index: return -1e9    # not a candidate => unprofitable at best-case rate (stage A)
        r=R.loc[b]
        pe=r.get(f'{col}_profit_exact'); pi=r.get(f'{col}_profit_interp')
        if pe==pe and pe is not None: return float(pe)
        if pi==pi and pi is not None and pi>0: return float(pi)   # exact eval missing (should not happen for pi>-0.5)
        return -1e9
    pr=pd.Series({b:prof(b) for b in ev})
    eps=[];cur=None
    for i,b in enumerate(ev):
        if pr[b]>thr:
            if cur is None: cur=dict(start_block=b,blocks=[b])
            else: cur['blocks'].append(b)
        else:
            if cur is not None:
                cur['next_event_block']=b; eps.append(cur); cur=None
    if cur is not None: cur['next_event_block']=None; eps.append(cur)
    rows=[]
    for k,e in enumerate(eps):
        bl=e['blocks']; pk=max(bl,key=lambda b:pr[b]); r=R.loc[pk]
        rows.append(dict(episode_id=k,start_block=bl[0],end_block=bl[-1],next_event_block=e['next_event_block'],n_event_blocks=len(bl),peak_block=pk,
            start_ts=int(R.loc[bl[0],'ts']),end_ts=int(R.loc[bl[-1],'ts']),peak_profit_usd=pr[pk],peak_X_feusd=r.get(f'{col}_X'),peak_rate=r.get(f'{col}_rate_exact'),
            peak_cost_usd=r.get(f'{col}_cost_usd'),peak_rev_usd=r.get(f'{col}_rev'),peak_gas_usd=r.get('gas_usd'),peak_alloc=r.get(f'{col}_alloc'),P_whype=r.P_whype,
            share_wst=r.share_wst,share_other=r.share_other,rev_direct_pool_usd=r.get(f'{col}_rev_direct')))
    return pd.DataFrame(rows),pr,R
if __name__=='__main__':
    E,pr,R=build()
    pd.set_option('display.width',250);pd.set_option('display.max_columns',40)
    print(len(E)); print(E.peak_profit_usd.describe(percentiles=[.1,.25,.5,.75,.9,.99]))
    print(E.nlargest(12,'peak_profit_usd')[['episode_id','start_block','n_event_blocks','peak_block','peak_profit_usd','peak_X_feusd','peak_alloc']])
