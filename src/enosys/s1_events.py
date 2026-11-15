import sys,json;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
from common import *
import pandas as pd
R=json.load(open('/home/user/arbnominal/data/enosys/raw/range.json'))
S,E=R["start_block"],R["head"]
TMS={"FXRP":"0xc46e7d0538494feb82b460b9723daba0508c8fb1","WFLR":"0xb6cb0c5301d4e6e227ba490cee7b92eb954ac06d","stXRP":"0x3866d5ea3c04a1371d8c6f75529064455eb43220","sFLR":"0xb7997ecdce5db9036c54e128d9efbcdcdc7c9303"}
T=topic("Redemption(uint256,uint256,uint256,uint256,uint256,uint256)")
def logs(a,b,addr):
    return rpc("eth_getLogs",[{"fromBlock":hex(a),"toBlock":hex(b),"address":addr,"topics":[T]}])
rows=[];chunks=[];STEP=500000
a=S
while a<=E:
    b=min(a+STEP-1,E)
    for br,addr in TMS.items():
        r=logs(a,b,addr)
        for l in r:
            d=l["data"][2:];w=[int(d[i*64:(i+1)*64],16) for i in range(6)]
            rows.append(dict(branch=br,tm=addr,block=int(l["blockNumber"],16),tx=l["transactionHash"],log_index=int(l["logIndex"],16),attempted=str(w[0]),actual=str(w[1]),coll_sent=str(w[2]),coll_fee=str(w[3]),price=str(w[4]),redemption_price=str(w[5])))
        chunks.append((br,a,b,len(r),"ok"))
    a=b+1
df=pd.DataFrame(rows).sort_values(["block","log_index"])
df.to_parquet('/home/user/arbnominal/data/enosys/raw/redemption_events.parquet')
pd.DataFrame(chunks,columns=["branch","from","to","n","status"]).to_csv('/home/user/arbnominal/data/enosys/raw/chunks_events.csv',index=False)
print(len(df),df.tx.nunique(),len(chunks),"chunks all ok");print(df.groupby("branch").size())
