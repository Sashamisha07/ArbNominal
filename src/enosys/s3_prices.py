"""On-chain prices at each redemption block.
FLR/USD, XRP/USD: FtsoV2 (registry name FtsoV2 0x7bde...) getFeedById(bytes21) at block (eth_call, archive).
sFLR rate: sFLR.getPooledFlrByShares(1e18); stXRP rate: stXRP.convertToAssets(1e18) (6-dec share, ratio only)."""
import sys,json,time,requests;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
import pandas as pd
from common import *
from concurrent.futures import ThreadPoolExecutor
F="0x7bde3df0624114edb3a67dfe6753e62f4e7c1d20"
SF="0x12e605bc104e93b45e1ad99f9e555f659051c2bb";ST="0x4c18ff3c89632c3dd62e796c0afa5c07c4c1b2b3"
FLR="01464c522f55534400000000000000000000000000".ljust(64,"0");XRP="015852502f55534400000000000000000000000000".ljust(64,"0")
one=hex(10**18)[2:].rjust(64,"0")
g=sel("getFeedById(bytes21)")[2:]
CALLS=[("flr",F,g+FLR),("xrp",F,g+XRP),("sflr",SF,sel("getPooledFlrByShares(uint256)")[2:]+one),("stxrp",ST,sel("convertToAssets(uint256)")[2:]+one)]
blocks=sorted(set(pd.read_parquet('/home/user/arbnominal/data/enosys/raw/redemption_events.parquet').block))
# also pre-block (N-1) not needed for prices
def batch(bs):
    reqs=[];k=0
    for b in bs:
        for n,to,data in CALLS:
            reqs.append({"jsonrpc":"2.0","id":k,"method":"eth_call","params":[{"to":to,"data":"0x"+data},hex(b)]});k+=1
    for att in range(8):
        try:
            r=requests.post(RPCS[att%2],json=reqs,timeout=120).json()
            if isinstance(r,list) and len(r)==len(reqs):
                m={x["id"]:x.get("result") for x in r}
                if all(m.get(i) for i in range(len(reqs))):
                    out=[]
                    for j,b in enumerate(bs):
                        v=[m[j*4+i] for i in range(4)]
                        w=lambda h,o=0:int(h[2+64*o:66+64*o],16)
                        out.append(dict(block=b,flr_usd=w(v[0])/10**w(v[0],1),xrp_usd=w(v[1])/10**w(v[1],1),sflr_rate=w(v[2])/1e18,stxrp_rate=w(v[3])/1e18))
                    return out
        except Exception: pass
        time.sleep(1+att)
    return None
chunks=[blocks[i:i+2] for i in range(0,len(blocks),2)]
with ThreadPoolExecutor(6) as ex: res=list(ex.map(batch,chunks))
print("failed",sum(r is None for r in res))
rows=[x for r in res if r for x in r]
pd.DataFrame(rows).to_parquet('/home/user/arbnominal/data/enosys/raw/prices_by_block.parquet')
print(len(rows),len(blocks))
