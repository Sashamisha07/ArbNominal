"""Step-1 / 2a: all Swap events (UniV3) of the 3 CDP pools over the 90-day window (getLogs, cached parquet)."""
import sys,json;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
from common import *
import pandas as pd
R=json.load(open('/home/user/arbnominal/data/enosys/raw/range.json'));S,E=R["start_block"],R["head"]
POOLS={"CDP/USDT0":"0x975f0369d31f1dd79abf057ad369ae7d5b9f6fb4","CDP/FXRP":"0xf42a78ae4d16fde28ef6be2899561954bf6d958c","WFLR/CDP":"0x3596702a8bac8a8cff36f5c10a86db0e99f02984"}
T=topic("Swap(address,address,int256,int256,uint160,uint128,int24)")
def s(x,bits=256):
    x=int(x,16);return x-(1<<bits) if x>=1<<(bits-1) else x
rows=[];ch=[]
STEP=250000
for name,addr in POOLS.items():
    a=S
    while a<=E:
        b=min(a+STEP-1,E)
        r=rpc("eth_getLogs",[{"fromBlock":hex(a),"toBlock":hex(b),"address":addr,"topics":[T]}])
        for l in r:
            d=l["data"][2:];w=[d[i*64:(i+1)*64] for i in range(5)]
            rows.append(dict(pool=name,addr=addr,block=int(l["blockNumber"],16),tx=l["transactionHash"],logidx=int(l["logIndex"],16),amount0=str(s("0x"+w[0])),amount1=str(s("0x"+w[1])),sqrtP=str(int(w[2],16)),liq=str(int(w[3],16)),tick=s("0x"+w[4][-6:],24) if False else s("0x"+w[4],256)))
        ch.append((name,a,b,len(r)));a=b+1
df=pd.DataFrame(rows).sort_values(['block','logidx'])
df.to_parquet('/home/user/arbnominal/data/enosys/raw/cdp_pool_swaps.parquet')
pd.DataFrame(ch,columns=['pool','from','to','n']).to_csv('/home/user/arbnominal/data/enosys/raw/cdp_pool_swaps_chunks.csv',index=False)
print(df.groupby('pool').size(),df.block.min(),df.block.max())
