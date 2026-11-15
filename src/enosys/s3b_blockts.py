import sys,time,requests;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
import pandas as pd
from common import *
from concurrent.futures import ThreadPoolExecutor
blocks=sorted(set(pd.read_parquet('/home/user/arbnominal/data/enosys/raw/redemption_events.parquet').block))
def batch(bs):
    reqs=[{"jsonrpc":"2.0","id":i,"method":"eth_getBlockByNumber","params":[hex(b),False]} for i,b in enumerate(bs)]
    for att in range(8):
        try:
            r=requests.post(RPCS[att%2],json=reqs,timeout=60).json()
            if isinstance(r,list) and len(r)==len(bs):
                m={x["id"]:x.get("result") for x in r}
                if all(m.get(i) for i in range(len(bs))): return [dict(block=b,ts=int(m[i]["timestamp"],16),ntx=len(m[i]["transactions"])) for i,b in enumerate(bs)]
        except Exception: pass
        time.sleep(1+att)

chunks=[blocks[i:i+10] for i in range(0,len(blocks),10)]
with ThreadPoolExecutor(3) as ex: res=list(ex.map(batch,chunks))
print("failed",sum(x is None for x in res))
pd.DataFrame([y for x in res if x for y in x]).to_parquet('/home/user/arbnominal/data/enosys/raw/block_ts.parquet')
