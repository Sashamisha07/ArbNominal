"""Step-1 / 2b: Swap logs (price path) of the deep exit V3 pools (TVL >= $100k) + CR BaseRateUpdated/LastFeeOpTimeUpdated, 90-day window, cached.
Used only to screen (spot price at each block = sqrtP of last Swap <= block). Final numbers come from eth_call at block."""
import sys,json;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
from common import *
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
D='/home/user/arbnominal/data/enosys/'
R=json.load(open(D+'raw/range.json'));S0,E0=R["start_block"],R["head"]
ep=pd.read_csv(D+'exit_pools.csv');ep=ep[(ep.kind=='v3')&(ep.tvl_usd>=100000)]
ep=ep[~ep.pair.isin(['USDT0/USDC.e'])]
T=topic("Swap(address,address,int256,int256,uint160,uint128,int24)")
def s(x):
    x=int(x,16);return x-(1<<256) if x>=1<<255 else x
STEP=250000
def fetch(args):
    addr,a,b,topics=args
    return rpc("eth_getLogs",[{"fromBlock":hex(a),"toBlock":hex(b),"address":addr,"topics":topics}])
jobs=[];a=S0
while a<=E0:
    b=min(a+STEP-1,E0);jobs.append((a,b));a+=STEP
out=[]
with ThreadPoolExecutor(4) as ex:
    for _,r in ep.iterrows():
        res=list(ex.map(fetch,[(r.pool,a,b,[T]) for a,b in jobs]))
        n=0
        for lg in res:
            for l in lg:
                d=l["data"][2:];w=[d[i*64:(i+1)*64] for i in range(5)]
                out.append(dict(pool=r.pool,block=int(l["blockNumber"],16),logidx=int(l["logIndex"],16),tx=l["transactionHash"],amount0=str(s(w[0])),amount1=str(s(w[1])),sqrtP=str(int(w[2],16)),liq=str(int(w[3],16))));n+=1
        print(r.pool,r.pair,r.fee,n,flush=True)
pd.DataFrame(out).sort_values(['pool','block','logidx']).to_parquet(D+'raw/exit_pool_swaps.parquet')
# CR base rate events
rows=[]
for nm,sig in (("base","BaseRateUpdated(uint256)"),("lastop","LastFeeOpTimeUpdated(uint256)")):
    res=list(ex.map(fetch,[(CR,a,b,[topic(sig)]) for a,b in jobs])) if False else [fetch((CR,a,b,[topic(sig)])) for a,b in jobs]
    for lg in res:
        for l in lg: rows.append(dict(kind=nm,block=int(l["blockNumber"],16),logidx=int(l["logIndex"],16),tx=l["transactionHash"],value=str(int(l["data"],16))))
pd.DataFrame(rows).sort_values(['block','logidx']).to_parquet(D+'raw/cr_baserate_events.parquet')
print(len(out),len(rows))
