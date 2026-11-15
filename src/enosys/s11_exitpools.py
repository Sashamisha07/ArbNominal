"""Step-1 / 1b: exit pools (collateral -> stable). Factory getPool over every pair of {FXRP,WFLR,sFLR,stXRP,USDT0,USDC.e} x fee tiers
(100,500,1000,2500,3000,3040,10000) + the V3/V2 pools seen in redemption receipts (pools_used.csv). Keeps pools with liquidity>0 / reserves>0.
Output data/enosys/exit_pools.csv (pool, kind, token0, token1, fee, liquidity-or-reserves, n_swaps_in_redemptions)."""
import sys,itertools;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
from common import *
import pandas as pd
D='/home/user/arbnominal/data/enosys/'
F="0x17aa157ac8c54034381b840cb8f6bf7fc355f0de"
T={'FXRP':"0xad552a648c74d49e10027ab8a618a3ad4901c5be",'WFLR':"0x1d80c49bbbcd1c0911346656b529df9e5c2f783d",'sFLR':"0x12e605bc104e93b45e1ad99f9e555f659051c2bb",'stXRP':"0x4c18ff3c89632c3dd62e796c0afa5c07c4c1b2b3",'USDT0':"0xe7cd86e13ac4309349f30b3435a9d337750fc82d",'USDC.e':"0xfbda5f676cb37624f28265a144a48b0d6e87d3b6"}
SYM={v:k for k,v in T.items()}
rows={}
for (a,ta),(b,tb) in itertools.combinations(T.items(),2):
    for fee in (100,500,1000,2500,3000,3040,10000):
        p=int(call(F,"getPool(address,address,uint24)",pad(ta)+pad(tb)+hex(fee)[2:].rjust(64,"0")),16)
        if p:
            p='0x%040x'%p;liq=int(call(p,"liquidity()"),16)
            rows[p]=dict(pool=p,kind='v3',token0='0x'+call(p,"token0()")[-40:],token1='0x'+call(p,"token1()")[-40:],fee=fee,liq_or_res=liq)
used=pd.read_csv(D+'pools_used.csv')
for _,r in used.iterrows():
    if r.token0 in SYM and r.token1 in SYM and r.address not in rows:
        if r.kind=='v3': rows[r.address]=dict(pool=r.address,kind='v3',token0=r.token0,token1=r.token1,fee=int(r.fee),liq_or_res=int(call(r.address,"liquidity()"),16))
        else:
            res=call(r.address,"getReserves()");rows[r.address]=dict(pool=r.address,kind='v2',token0=r.token0,token1=r.token1,fee=None,liq_or_res=int(res[2:66],16))
df=pd.DataFrame(rows.values())
df['pair']=df.token0.map(SYM)+'/'+df.token1.map(SYM)
n=used.groupby('address').n_swaps.sum();df['n_swaps_in_redemptions']=df.pool.map(n).fillna(0).astype(int)
df=df[df.liq_or_res>0].sort_values(['pair','fee']);df.to_csv(D+'exit_pools.csv',index=False)
print(df.to_string())
