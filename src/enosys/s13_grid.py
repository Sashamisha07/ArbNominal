"""Step-1 / 2c: oracle + branch-state grid (screening inputs), resumable (parts cached in raw/grid_parts/).
 every 200 blocks : FTSOv2 getFeedById FLR/USD, XRP/USD (eth_call at block)
 every 3000 blocks: sFLR.getPooledFlrByShares, stXRP.convertToAssets, CDP.totalSupply, and per branch
                    TroveManager.getUnbackedPortionPriceAndRedeemability() -> (unbacked, price, redeemable)   [eth_call at block]
usage: python3 s13_grid.py [max_seconds]   (processes parts until the time budget is spent; rerun to continue)"""
import sys,json,os,time;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
from common import *
from rpcbatch import *
import pandas as pd
D='/home/user/arbnominal/data/enosys/';P=D+'raw/grid_parts/';os.makedirs(P,exist_ok=True)
R=json.load(open(D+'raw/range.json'));S0,E0=R["start_block"],R["head"]
F="0x7bde3df0624114edb3a67dfe6753e62f4e7c1d20"
SF="0x12e605bc104e93b45e1ad99f9e555f659051c2bb";ST="0x4c18ff3c89632c3dd62e796c0afa5c07c4c1b2b3"
FLR="01464c522f55534400000000000000000000000000".ljust(64,"0");XRP="015852502f55534400000000000000000000000000".ljust(64,"0")
g="0x"+sel("getFeedById(bytes21)")[2:]
TMS={"FXRP":"0xc46e7d0538494feb82b460b9723daba0508c8fb1","WFLR":"0xb6cb0c5301d4e6e227ba490cee7b92eb954ac06d","stXRP":"0x3866d5ea3c04a1371d8c6f75529064455eb43220","sFLR":"0xb7997ecdce5db9036c54e128d9efbcdcdc7c9303"}
w=lambda h,o=0:int(h[2+64*o:66+64*o],16)
def ftso(bs):
    reqs=[ec(F,g+FLR,b) for b in bs]+[ec(F,g+XRP,b) for b in bs]
    r=batch(reqs);n=len(bs)
    return [dict(block=b,flr_usd=w(r[i]["result"])/10**w(r[i]["result"],1),xrp_usd=w(r[n+i]["result"])/10**w(r[n+i]["result"],1)) for i,b in enumerate(bs)]
one=hex(10**18)[2:].rjust(64,"0")
def branch(b):
    reqs=[ec(SF,"0x"+sel("getPooledFlrByShares(uint256)")[2:]+one,b),ec(ST,"0x"+sel("convertToAssets(uint256)")[2:]+one,b),ec(CDP,"0x"+sel("totalSupply()")[2:],b)]+[ec(t,"0x"+sel("getUnbackedPortionPriceAndRedeemability()")[2:],b) for t in TMS.values()]
    r=batch(reqs[:5])+batch(reqs[5:])
    d=dict(block=b,sflr_rate=w(r[0]["result"])/1e18,stxrp_rate=w(r[1]["result"])/1e18,cdp_supply=w(r[2]["result"])/1e18)
    for k,x in zip(TMS,r[3:]):
        h=x["result"];d[k+"_unbacked"]=w(h)/1e18;d[k+"_price"]=w(h,1)/1e18;d[k+"_redeemable"]=bool(w(h,2))
    return d
budget=float(sys.argv[1]) if len(sys.argv)>1 else 500
t0=time.time()
def todo():
    jobs=[]
    bl=list(range(S0,E0,3000))
    for i in range(0,len(bl),100): jobs.append(("branch",i,bl[i:i+100]))
    bl=list(range(S0,E0,200))
    for i in range(0,len(bl),500): jobs.append(("ftso",i,bl[i:i+500]))
    return [j for j in jobs if not os.path.exists(f"{P}{j[0]}_{j[1]}.parquet")]
jobs=todo();print("parts left",len(jobs),flush=True)
for kind,i,bl in jobs:
    if time.time()-t0>budget: break
    if kind=="branch": res=pmap(bl,branch,5)
    else: res=[x for c in pmap([bl[j:j+10] for j in range(0,len(bl),10)],ftso,5) for x in c]
    pd.DataFrame(res).to_parquet(f"{P}{kind}_{i}.parquet");print(kind,i,round(time.time()-t0),flush=True)
print("parts left",len(todo()))
