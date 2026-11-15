"""Step-1 / 5: net profit per evaluated block, episodes, totals, step-2 match. -> data/enosys/episodes.csv (primary: size capped at CAP CDP),
episodes_uncapped.csv, raw/episodes_blocks.csv, step1_summary.json
CAP = 10,000 CDP ~ largest single redemption ever seen in the 90 days (9,483 CDP); above it branch trove capacity / single-route exit depth are not verified."""
import sys,glob,json;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
from common import *
from rpcbatch import *
import pandas as pd,numpy as np
D='/home/user/arbnominal/data/enosys/';R=D+'raw/';P=R+'confirm_parts/'
GAP=300;CAP=10000
S=pd.read_parquet(R+'screen.parquet')
cols=['block','x','ok','rate','buy_usdt0','exit_usdt0','profit_gross','out_FXRP','out_WFLR','out_stXRP','out_sFLR']
fs=[pd.read_parquet(f) for f in glob.glob(P+'*_*.parquet')];fs=[f for f in fs if len(f)]
Aall=pd.concat([pd.read_parquet(f) for f in glob.glob(P+'A_*.parquet')])
E=pd.concat([f[cols] for f in fs]);E=E[E.ok].copy()
rd=pd.read_csv(D+'redemptions.csv');atom=rd[rd.atomic_label=='atomic'];GU=float(atom.gas_used.median())
samp=list(rd.block.drop_duplicates().sample(200,random_state=2))
bl=sorted(set(E.block))+samp
def gb(bs):
    r=batch([{"jsonrpc":"2.0","method":"eth_getBlockByNumber","params":[hex(int(b)),False]} for b in bs]);return [(b,int(x["result"]["baseFeePerGas"],16)) for b,x in zip(bs,r)]
bf=dict(x for c in pmap([bl[i:i+10] for i in range(0,len(bl),10)],gb,6) for x in c)
smp=rd[rd.block.isin(samp)].drop_duplicates('block')
prio=float(np.median(smp.eff_gas_price.values-smp.block.map(bf).values))
print("median gasUsed",GU,"median priority wei",prio)
fl=S.set_index('block').flr
rt=rd[['tx','block','eoa','contract','atomic_label','flow_net_usd','cdp_redeemed']].sort_values('block');rb=rt.block.values
def build(Ex):
    best=Ex.sort_values('profit_gross').groupby('block').last().reset_index()
    best['n_sizes']=best.block.map(Ex.groupby('block').size())
    best['base_fee']=best.block.map(bf);best['gas_usd']=GU*(best.base_fee+prio)/1e18*best.block.map(fl)
    best['net']=best.profit_gross-best.gas_usd
    best=best.merge(S[['block','ts_est','px_cdp','margin']],on='block')
    prof=best[best.net>0].sort_values('block').reset_index(drop=True)
    pos={b:i for i,b in enumerate(S.block.values)};ps=prof.block.map(pos).values
    prof['ep']=np.cumsum(np.r_[True,(np.diff(ps)!=1)|(np.diff(prof.block.values)>GAP)])-1
    rows=[]
    for k,g in prof.groupby('ep'):
        m=g.loc[g.net.idxmax()]
        e=dict(ep=k,start_block=g.block.min(),end_block=g.block.max(),n_prof_blocks=len(g),start_ts=g.ts_est.min(),best_block=m.block,best_x_cdp=m.x,profit_net_usd=m.net,profit_gross_usd=m.profit_gross,gas_usd=m.gas_usd,rate=m.rate,px_cdp=m.px_cdp,buy_usdt0=m.buy_usdt0,exit_usdt0=m.exit_usdt0,n_sizes_at_best=m.n_sizes)
        i0=np.searchsorted(rb,e['start_block'],'left');i1=np.searchsorted(rb,e['end_block']+1,'right');t=rt.iloc[i0:i1]
        e.update(captured=len(t)>0,n_redemption_tx_in_window=len(t),cdp_redeemed_in_window=t.cdp_redeemed.sum(),delay_blocks=(t.block.min()-e['start_block']) if len(t) else np.nan,
                 first_eoa=t.eoa.iloc[0] if len(t) else None,first_contract=t.contract.iloc[0] if len(t) else None,captured_net_flow_usd=t.flow_net_usd.sum() if len(t) else 0.0)
        rows.append(e)
    ep=pd.DataFrame(rows);ep['month30']=((ep.start_ts-S.ts_est.min())//(30*86400)).astype(int)
    return ep,prof
def summ(ep):
    return dict(n_episodes=len(ep),episodes_per_30d=len(ep)/3,usd_per_30d=float(ep.profit_net_usd.sum()/3),total_usd=float(ep.profit_net_usd.sum()),median_usd=float(ep.profit_net_usd.median()),
     quantiles={str(q):float(ep.profit_net_usd.quantile(q)) for q in (.1,.25,.5,.75,.9,.95,.99)},max_usd=float(ep.profit_net_usd.max()),
     captured_share_n=float(ep.captured.mean()),captured_share_profit=float(ep[ep.captured].profit_net_usd.sum()/ep.profit_net_usd.sum()),
     delay_quantiles={str(q):float(ep.delay_blocks.quantile(q)) for q in (.25,.5,.75,.9)},share_captured_delay_le1=float((ep.delay_blocks<=1).sum()/len(ep)),
     unclaimed_n=int((~ep.captured).sum()),unclaimed_usd=float(ep[~ep.captured].profit_net_usd.sum()),unclaimed_median=float(ep[~ep.captured].profit_net_usd.median()),
     by_month30={int(m):dict(n=int(len(g)),usd=float(g.profit_net_usd.sum()),captured_n=float(g.captured.mean())) for m,g in ep.groupby('month30')})
epc,pc=build(E[E.x<=CAP]);epu,pu=build(E)
epc.to_csv(D+'episodes.csv',index=False);epu.to_csv(D+'episodes_uncapped.csv',index=False);pc.to_csv(R+'episodes_blocks.csv',index=False)
sm=dict(window_days=90,n_evaluated_blocks=len(S),n_candidate_blocks=int((S.margin>-0.0002).sum()),n_stageA_pass=int(Aall[Aall.pass_A].block.nunique()),n_profitable_blocks_capped=len(pc),median_gasUsed=GU,priority_wei=prio,CAP=CAP,capped=summ(epc),uncapped=summ(epu))
json.dump(sm,open(D+'step1_summary.json','w'),indent=1,default=float);print(json.dumps(sm,indent=1,default=float))
pd.set_option('display.width',250);print(epc.sort_values('profit_net_usd',ascending=False).head(10)[['ep','start_block','end_block','n_prof_blocks','best_block','best_x_cdp','profit_net_usd','rate','captured','delay_blocks','n_redemption_tx_in_window','captured_net_flow_usd']].to_string())
