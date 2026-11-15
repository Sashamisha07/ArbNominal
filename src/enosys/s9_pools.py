"""Step-1 / 1: which CDP pools and exit pools do the bots use.
Swap events (UniV3 0xc42079f9.., UniV2 0xd78ad95f..) inside the 8,928 redemption-tx receipts -> pool, tokens, fee, swap count, share.
Plus factory.getPool discovery of every Enosys V3 CDP pool (all fee tiers) with current liquidity, to see if bots skip a pool."""
import sys;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
from common import *
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
D='/home/user/arbnominal/data/enosys/'
l=pd.read_parquet(D+'raw/receipt_logs.parquet')
V3=topic("Swap(address,address,int256,int256,uint160,uint128,int24)");V2=topic("Swap(address,uint256,uint256,uint256,uint256,address)")
sw=l[l.topic0.isin([V3,V2])]
g=sw.groupby(['address','topic0']).agg(n_swaps=('tx','size'),n_tx=('tx','nunique')).reset_index()
g['kind']=g.topic0.map({V3:'v3',V2:'v2'})
def meta(a):
    t0='0x'+call(a,"token0()")[-40:];t1='0x'+call(a,"token1()")[-40:]
    fee=int(call(a,"fee()"),16) if a in v3set else None
    return t0,t1,fee
v3set=set(g[g.kind=='v3'].address)
with ThreadPoolExecutor(6) as ex: m=list(ex.map(meta,g.address))
g['token0'],g['token1'],g['fee']=zip(*m)
SYM={CDP.lower():'CDP',"0xe7cd86e13ac4309349f30b3435a9d337750fc82d":'USDT0',"0xfbda5f676cb37624f28265a144a48b0d6e87d3b6":'USDC.e',"0xad552a648c74d49e10027ab8a618a3ad4901c5be":'FXRP',"0x1d80c49bbbcd1c0911346656b529df9e5c2f783d":'WFLR',"0x12e605bc104e93b45e1ad99f9e555f659051c2bb":'sFLR',"0x4c18ff3c89632c3dd62e796c0afa5c07c4c1b2b3":'stXRP'}
g['pair']=g.token0.map(lambda x:SYM.get(x,x[:8]))+'/'+g.token1.map(lambda x:SYM.get(x,x[:8]))
g['n_redemption_tx']=len(set(l.tx[l.topic0=="0x84ec8e1674d62e3a8ff294b1a7f53527d2d10291765fadf94e0ce431b2334334"]))
g=g.sort_values('n_swaps',ascending=False)
# factory discovery of CDP pools
F="0x17aa157ac8c54034381b840cb8f6bf7fc355f0de"
toks=[k for k in SYM if k!=CDP.lower()]
rows=[]
for t in toks:
    for fee in (100,500,2500,3000,10000):
        a=int(call(F,"getPool(address,address,uint24)",pad(CDP)+pad(t)+hex(fee)[2:].rjust(64,"0")),16)
        if a:
            a='0x%040x'%a;rows.append(dict(pool=a,pair='CDP/'+SYM[t],fee=fee,liquidity=int(call(a,"liquidity()"),16),
              bal_cdp=int(call(CDP,"balanceOf(address)",pad(a)),16)/1e18,n_swaps_in_redemptions=int(g[g.address==a].n_swaps.sum())))
fd=pd.DataFrame(rows)
g.to_csv(D+'pools_used.csv',index=False);fd.to_csv(D+'cdp_pools_factory.csv',index=False)
pd.set_option('display.width',250)
print(g[['address','kind','pair','fee','n_swaps','n_tx']].head(25).to_string());print(fd.to_string())
