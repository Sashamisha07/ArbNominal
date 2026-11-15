# Scan logs for CR, 4 TroveManagers and feUSD pools in one multi-address getLogs, 1000-block windows.
import os, sys, time, threading
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
from common import *
START,END=43364179,51268911   # 90d before END (END=head at start of study, 2026-11-14)
TMS=['0x3100f4e7bda2ed2452d9a57eb30260ab071bbe62','0xbbe5f227275f24b64bd290a91f55723a00214885','0x7c07bb77b1cf9a5b40d92f805c10d90c90957e4a','0x58446c58caa8a6f6cc8be343f812ebf0b997c001']
POOLS=['0xaa00bf46394774938922e282f6c4b07f5059651f','0x44a59f7859f199768e585133e0a5ab2da1350600','0x7d31b4a859d73532741cf19153cafe2c21ef03c4','0x2effc5cb7ca6a299cc68b79c5e21dd3d4f29c585','0xc53f8ea77fad9a896440675d4e21abe50f40321f','0x97a4f83a383b560b92f7c6a80056abdca4495ef2','0xff4efafbbee7e223e4f828cd26902a3ba72e3b23','0xd3560bb623bc17b36cae548b67abe396a2949550','0xcf2dc7a53a81ba3280938666d57f244aafee6abc','0xeb01c8e4f5f4527516a676cea7d8603f22789ec8','0x3413b8ec7cce2ffecde1977af9c164d149eef4aa','0x4e162ad7e3245815fd64b146cd3c83b74a12cbe4','0xd5ae1936f7ad0e3f5eb35439042a7b6e1323bfce','0x19eda5b33d87041e0b3cccb9368fd17024838526','0x84d5a87db2001cd21aa2f13f04166bf7bfe4de37','0x9b14b3e8eaeb2f2791c48c22e4ae9dcb21908c60','0xbb22016ddb240f82eae1bbb254ea12e0e46ca673','0x966ce2658690a3f08ac6458c6f06db163f83b906','0xfe91de555914cff5ee6175d2084e7d454566e7c6','0xe074c223894188088fdedfb61b31ca52a0245028']
ADDRS=[CR]+TMS+POOLS
SHARD=100000
WIN=20000
sem=threading.Semaphore(4)
def getlogs(lo,hi):
    while True:
        with sem:
            try:
                r=_post(lo,hi)
            except Exception as e:
                r=str(e)
        if isinstance(r,list): return r
        if 'rate' in r.lower(): time.sleep(1.5); continue
        if hi>lo and ('limit' in r.lower() or 'range' in r.lower() or 'timeout' in r.lower() or 'size' in r.lower() or 'more than' in r.lower() or 'exceed' in r.lower()):
            m=(lo+hi)//2
            return getlogs(lo,m)+getlogs(m+1,hi)
        print('err',lo,hi,r,flush=True); time.sleep(3)
def _post(lo,hi):
    r=requests.post(RPC,json={"jsonrpc":"2.0","id":1,"method":"eth_getLogs","params":[{"address":ADDRS,"fromBlock":hex(lo),"toBlock":hex(hi)}]},timeout=90)
    j=r.json()
    if 'error' in j: return str(j['error'])
    return j['result']
def shard(s):
    fn=f'{RAW}/logs_{s}.parquet'
    if os.path.exists(fn): return
    hi_s=min(s+SHARD-1,END)
    wins=[(x,min(x+WIN-1,hi_s)) for x in range(s,hi_s+1,WIN)]
    with ThreadPoolExecutor(4) as ex: res=list(ex.map(lambda p:getlogs(*p),wins))
    rows=[]
    for lg in res:
        for l in lg:
            rows.append(dict(block=int(l['blockNumber'],16),txhash=l['transactionHash'],txindex=int(l['transactionIndex'],16),logindex=int(l['logIndex'],16),address=l['address'].lower(),topic0=l['topics'][0] if l['topics'] else None,topics='|'.join(l['topics']),data=l['data']))
    pd.DataFrame(rows,columns=['block','txhash','txindex','logindex','address','topic0','topics','data']).to_parquet(fn)
    print('done',s,len(rows),time.strftime('%X'),flush=True)
if __name__=='__main__':
    for s in range(START,END+1,SHARD): shard(s)
    print('ALL DONE')
