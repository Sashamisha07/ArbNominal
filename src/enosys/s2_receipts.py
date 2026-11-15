import sys,json,time,requests;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
import pandas as pd
from common import *
from concurrent.futures import ThreadPoolExecutor
d=pd.read_parquet('/home/user/arbnominal/data/enosys/raw/redemption_events.parquet')
txs=sorted(set(d.tx))
def batch(chunk):
    for attempt in range(8):
        u=RPCS[attempt%2]
        try:
            r=requests.post(u,json=[{"jsonrpc":"2.0","id":i,"method":"eth_getTransactionReceipt","params":[x]} for i,x in enumerate(chunk)],timeout=60).json()
            if isinstance(r,list) and len(r)==len(chunk):
                m={x["id"]:x.get("result") for x in r}
                if all(m.get(i) for i in range(len(chunk))): return [m[i] for i in range(len(chunk))]
        except Exception as e: pass
        time.sleep(1+attempt)
    return None
chunks=[txs[i:i+8] for i in range(0,len(txs),8)]
with ThreadPoolExecutor(6) as ex: res=list(ex.map(batch,chunks))
fails=[i for i,r in enumerate(res) if r is None]
print("failed chunks",len(fails))
rc=[];lg=[]
for r in res:
    if not r: continue
    for x in r:
        rc.append(dict(tx=x["transactionHash"],block=int(x["blockNumber"],16),txindex=int(x["transactionIndex"],16),frm=x["from"],to=x["to"],status=int(x["status"],16),gas_used=int(x["gasUsed"],16),eff_gas_price=int(x["effectiveGasPrice"],16)))
        for l in x["logs"]:
            lg.append(dict(tx=x["transactionHash"],block=int(x["blockNumber"],16),logidx=int(l["logIndex"],16),address=l["address"],topic0=l["topics"][0] if l["topics"] else None,topic1=l["topics"][1] if len(l["topics"])>1 else None,topic2=l["topics"][2] if len(l["topics"])>2 else None,topic3=l["topics"][3] if len(l["topics"])>3 else None,data=l["data"]))
pd.DataFrame(rc).to_parquet('/home/user/arbnominal/data/enosys/raw/receipts.parquet')
pd.DataFrame(lg).to_parquet('/home/user/arbnominal/data/enosys/raw/receipt_logs.parquet')
print(len(rc),len(txs),len(lg))
