# price of feUSD after each swap in each pool (v3-style via sqrtPriceX96; v2 via Sync)
import glob, pandas as pd, numpy as np
from common import *
from fetch_receipts import load_logs
T_SWAP='0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67'
T_SYNC='0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1'
USDT0='0xb8ce59fc3717ada4c02eadf9682a9e934f625ebb'; USDHL='0xb50a96253abdf803d85efcdce07ad8becbc52bd5'; USDXL='0xca79db4b49f608ef54a5cb813fbed3a6387bc645'; WHYPE='0x5555555555555555555555555555555555555555'
# pool -> (kind, quote token, quote decimals, label)
V3={'0x44a59f7859f199768e585133e0a5ab2da1350600':(USDT0,6,'PX feUSD/USDT0 0.01%'),'0x7d31b4a859d73532741cf19153cafe2c21ef03c4':(USDT0,6,'HS feUSD/USDT0 0.01%'),
 '0x2effc5cb7ca6a299cc68b79c5e21dd3d4f29c585':(USDHL,6,'HS feUSD/USDHL 0.01%'),'0x97a4f83a383b560b92f7c6a80056abdca4495ef2':(USDXL,18,'HS feUSD/USDXL 0.01%'),
 '0xc53f8ea77fad9a896440675d4e21abe50f40321f':(WHYPE,18,'HS feUSD/WHYPE 0.3%'),'0xff4efafbbee7e223e4f828cd26902a3ba72e3b23':(WHYPE,18,'Laminar feUSD/WHYPE 0.3%'),
 '0xd3560bb623bc17b36cae548b67abe396a2949550':(USDXL,18,'Kitten-v3 feUSD/USDXL'),'0xcf2dc7a53a81ba3280938666d57f244aafee6abc':(WHYPE,18,'Kitten-v3 feUSD/WHYPE'),
 '0x3413b8ec7cce2ffecde1977af9c164d149eef4aa':(WHYPE,18,'Laminar feUSD/WHYPE 0.05%'),'0x4e162ad7e3245815fd64b146cd3c83b74a12cbe4':(USDT0,6,'Kitten-v3 feUSD/USDT0'),
 '0xd5ae1936f7ad0e3f5eb35439042a7b6e1323bfce':(USDT0,6,'Hybra feUSD/USDT0'),'0x19eda5b33d87041e0b3cccb9368fd17024838526':(USDHL,6,'HS feUSD/USDHL 0.05%'),
 '0xbb22016ddb240f82eae1bbb254ea12e0e46ca673':(WHYPE,18,'PX feUSD/WHYPE 0.3%')}
V2={'0xeb01c8e4f5f4527516a676cea7d8603f22789ec8':(WHYPE,18,'Kitten-v2 feUSD/WHYPE'),'0x9b14b3e8eaeb2f2791c48c22e4ae9dcb21908c60':(USDXL,18,'Kitten-v2 feUSD/USDXL'),
 '0xfe91de555914cff5ee6175d2084e7d454566e7c6':(USDHL,6,'Hybra-v2 feUSD/USDHL'),'0xe074c223894188088fdedfb61b31ca52a0245028':(WHYPE,18,'HS-v2 feUSD/WHYPE')}
def s256(h): 
    v=int(h,16); return v-2**256 if v>=2**255 else v
def build():
    L=load_logs(); rows=[]
    for r in L[L.topic0==T_SWAP].itertuples():
        if r.address in V3:
            q,qd,lab=V3[r.address]; d=r.data[2:]
            a0=s256(d[0:64]); a1=s256(d[64:128]); sp=int(d[128:192],16)
            px=(sp/2**96)**2*10**(18-qd)   # quote-token per feUSD
            rows.append((r.block,r.logindex,r.txhash,r.address,lab,q,px,a0/1e18,a1/10**qd))
    for r in L[L.topic0==T_SYNC].itertuples():
        if r.address in V2:
            q,qd,lab=V2[r.address]; d=r.data[2:]
            r0=int(d[0:64],16);r1=int(d[64:128],16)
            if r0>0: rows.append((r.block,r.logindex,r.txhash,r.address,lab,q,(r1/10**qd)/(r0/1e18),np.nan,np.nan))
    P=pd.DataFrame(rows,columns=['block','logindex','txhash','pool','label','quote','px_q','d_feusd','d_quote'])
    return P.sort_values(['block','logindex']).reset_index(drop=True)
if __name__=='__main__':
    P=build(); P.to_parquet(f'{RAW}/pool_prices_from_logs.parquet')
    print(len(P)); 
    st=P[P.quote.isin([USDT0,USDHL,USDXL])]
    print(st.groupby('label').px_q.describe(percentiles=[.01,.05,.5,.95,.99]).to_string())
