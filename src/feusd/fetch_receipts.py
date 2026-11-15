# receipts + tx objects for all redemption txs (CR BaseRateUpdated) -> raw parquet
import glob, os, json, time
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
from common import *
TOP_BR='0xc454ee9b76c52f782a256af821b857ca6e125d1e3333bcede402fec2bed9600c'
def load_logs():
    return pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f'{RAW}/logs_*.parquet'))],ignore_index=True)
def fetch(h):
    r=rpc('eth_getTransactionReceipt',[h]); t=rpc('eth_getTransactionByHash',[h])
    return r,t
if __name__=='__main__':
    L=load_logs(); txs=sorted(L[(L.address==CR)&(L.topic0==TOP_BR)].txhash.unique())
    print(len(txs),'redemption txs')
    fn=f'{RAW}/redemption_receipts.parquet'; fl=f'{RAW}/redemption_receipt_logs.parquet'
    t0=time.time()
    with ThreadPoolExecutor(4) as ex: res=list(ex.map(fetch,txs))
    rows=[];lrows=[]
    for r,t in res:
        rows.append(dict(txhash=r['transactionHash'],block=int(r['blockNumber'],16),txindex=int(r['transactionIndex'],16),status=int(r['status'],16),frm=r['from'].lower(),to=(r['to'] or '').lower(),gasUsed=int(r['gasUsed'],16),effGasPrice=int(r['effectiveGasPrice'],16),gas=int(t['gas'],16),input=t['input'],value=int(t['value'],16),maxFee=t.get('maxFeePerGas'),maxPrio=t.get('maxPriorityFeePerGas'),type=t.get('type')))
        for l in r['logs']:
            lrows.append(dict(txhash=r['transactionHash'],block=int(r['blockNumber'],16),logindex=int(l['logIndex'],16),address=l['address'].lower(),topics='|'.join(l['topics']),topic0=l['topics'][0] if l['topics'] else None,data=l['data']))
    pd.DataFrame(rows).to_parquet(fn); pd.DataFrame(lrows).to_parquet(fl)
    print('done',len(rows),len(lrows),time.time()-t0)
