"""Balance method inputs: balanceOf / eth_getBalance at block N-1 and N for accounts {from,to} and tokens they touched in the tx (+native)."""
import sys,time,requests,json;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
import pandas as pd
from common import *
from concurrent.futures import ThreadPoolExecutor
R='/home/user/arbnominal/data/enosys/raw/'
PRICED={"0x6cd3a5ba46fa254d4d2e3c2b37350ae337e94a0f","0xad552a648c74d49e10027ab8a618a3ad4901c5be","0x1d80c49bbbcd1c0911346656b529df9e5c2f783d","0x12e605bc104e93b45e1ad99f9e555f659051c2bb","0x4c18ff3c89632c3dd62e796c0afa5c07c4c1b2b3","0xe7cd86e13ac4309349f30b3435a9d337750fc82d","0xfbda5f676cb37624f28265a144a48b0d6e87d3b6"}
r=pd.read_parquet(R+'receipts.parquet');l=pd.read_parquet(R+'receipt_logs.parquet')
TR="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
t=l[(l.topic0==TR)&l.topic3.isna()&l.topic2.notna()&l.address.isin(PRICED)]
pairs=set()
accs={x.tx:(x.block,{x.frm.lower(),(x.to or '').lower()}) for x in r.itertuples()}
for x in t.itertuples():
    b,a=accs[x.tx]
    for w in ('0x'+x.topic1[-40:],'0x'+x.topic2[-40:]):
        if w in a: pairs.add((w,x.address,b))
for tx,(b,a) in accs.items():
    for w in a: pairs.add((w,'NATIVE',b))
need=set()
for w,tk,b in pairs: need|={(w,tk,b-1),(w,tk,b)}
need=sorted(need,key=lambda z:(z[2],z[0],z[1]))
print("calls",len(need),flush=True)
bal=sel("balanceOf(address)")[2:]
def req(i,w,tk,b):
    if tk=='NATIVE': return {"jsonrpc":"2.0","id":i,"method":"eth_getBalance","params":[w,hex(b)]}
    return {"jsonrpc":"2.0","id":i,"method":"eth_call","params":[{"to":tk,"data":"0x"+bal+w[2:].rjust(64,"0")},hex(b)]}
def batch(ch):
    reqs=[req(i,*x) for i,x in enumerate(ch)]
    for att in range(8):
        try:
            rr=requests.post(RPCS[att%2],json=reqs,timeout=60).json()
            if isinstance(rr,list) and len(rr)==len(ch):
                m={x["id"]:x.get("result") for x in rr}
                if all(m.get(i) is not None for i in range(len(ch))):
                    return [dict(acct=x[0],token=x[1],block=x[2],bal=str(int(m[i],16))) for i,x in enumerate(ch)]
        except Exception: pass
        time.sleep(1+att)
    return None
chunks=[need[i:i+10] for i in range(0,len(need),10)]
with ThreadPoolExecutor(6) as ex: res=list(ex.map(batch,chunks))
print("failed chunks",sum(x is None for x in res),"of",len(chunks))
pd.DataFrame([y for x in res if x for y in x]).to_parquet(R+'balances.parquet')
