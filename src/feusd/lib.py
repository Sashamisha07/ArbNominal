import os, glob, pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor
from common import *
from keccak import sel as SEL
TMS={'WHYPE':'0x3100f4e7bda2ed2452d9a57eb30260ab071bbe62','feUBTC':'0xbbe5f227275f24b64bd290a91f55723a00214885','kHYPE':'0x7c07bb77b1cf9a5b40d92f805c10d90c90957e4a','wstHYPE':'0x58446c58caa8a6f6cc8be343f812ebf0b997c001'}
TOK={'USDT0':'0xb8ce59fc3717ada4c02eadf9682a9e934f625ebb','USDHL':'0xb50a96253abdf803d85efcdce07ad8becbc52bd5','WHYPE':'0x5555555555555555555555555555555555555555','WSTHYPE':'0x94e8396e0869c9f2200760af0621afd240e1cf38','FEUSD':FEUSD.lower(),'USDe':'0x5d3a1ff2b6bab83b63cd9ad0787074081a52ef34','USDC':'0xb88339cb7199b77e23db6e890353e22632ba630f'}
QPX='0x239F11a7A3E08f2B8110D4CA9F6b95d4c8865258'; QHS='0x03A918028f22D9E1473B7959C927AD7425A45C7C'
MORPHO='0x68e37de8d93d3496ae143f2e900490f6280c57cd'
PAR=4
def pmap(f,xs,n=PAR):
    with ThreadPoolExecutor(n) as ex: return list(ex.map(f,xs))
def cached_blocks(blocks):
    fn=f'{RAW}/block_headers.parquet'
    have=pd.read_parquet(fn) if os.path.exists(fn) else pd.DataFrame(columns=['block','ts','basefee','gasUsed','gasLimit','miner'])
    need=sorted(set(int(b) for b in blocks)-set(have.block))
    if need:
        def f(b):
            x=blk(b); return dict(block=b,ts=int(x['timestamp'],16),basefee=int(x['baseFeePerGas'],16),gasUsed=int(x['gasUsed'],16),gasLimit=int(x['gasLimit'],16),miner=x['miner'])
        new=pd.DataFrame(pmap(f,need)); have=pd.concat([have,new],ignore_index=True).drop_duplicates('block'); have.to_parquet(fn)
    return have.set_index('block')
# --- Liquity decay math (exact port) ---
E18=10**18
def decMul(x,y): return (x*y+E18//2)//E18
def decPow(base,minutes):
    minutes=min(minutes,525600000)
    if minutes==0: return E18
    y=E18;x=base;n=minutes
    while n>1:
        if n%2==0: x=decMul(x,x);n//=2
        else: y=decMul(x,y);x=decMul(x,x);n=(n-1)//2
    return decMul(x,y)
DECAY=998076443575628800; FLOOR=5*10**15
class BaseRate:
    """baseRate/lastFeeOperationTime trajectory rebuilt from CR events (BaseRateUpdated, LastFeeOpTimeUpdated)."""
    def __init__(self,L):
        c=L[L.address==CR]
        self.ev=[]  # (block, logindex, kind, value)
        for r in c.itertuples():
            v=int(r.data,16)
            self.ev.append((r.block,r.logindex,'b' if r.topic0.startswith('0xc454') else 't',v))
        self.ev.sort()
        self.keys=[e[0] for e in self.ev]
        b0=u(call(CR,'baseRate()','',START0)); t0=u(call(CR,'lastFeeOperationTime()','',START0))
        self.init=(b0,t0)
    def state(self,block):
        import bisect
        i=bisect.bisect_right(self.keys,block)
        b,t=self.init
        # replay all events up to block (cheap enough via cache)
        if not hasattr(self,'_cum'):
            self._cum=[];cb,ct=self.init
            for e in self.ev:
                if e[2]=='b':cb=e[3]
                else:ct=e[3]
                self._cum.append((cb,ct))
        return self._cum[i-1] if i>0 else self.init
    def decayed(self,block,ts):
        b,t=self.state(block)
        return b*decPow(DECAY,(ts-t)//60)//E18
START0=43364179
def load_logs():
    return pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f'{RAW}/logs_*.parquet'))],ignore_index=True)
def tm_state(tm,block):
    r=call(tm,'getUnbackedPortionPriceAndRedeemability()','',block)
    return u(r,0),u(r,1),bool(u(r,2))
