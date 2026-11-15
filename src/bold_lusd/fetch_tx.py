from common import *
from concurrent.futures import ThreadPoolExecutor
import glob
txs=set()
for f in glob.glob(RAW+'/*redemption_logs*.parquet'): txs|=set(pd.read_parquet(f).tx)
txs=sorted(txs);print(len(txs))
def rec(t):
    r=rpc('eth_getTransactionReceipt',[t]); x=rpc('eth_getTransactionByHash',[t])
    return {"tx":t,"block":int(r['blockNumber'],16),"txi":int(r['transactionIndex'],16),"from":r['from'].lower(),"to":(r['to'] or '').lower(),"status":int(r['status'],16),
      "gasUsed":int(r['gasUsed'],16),"effGasPrice":int(r['effectiveGasPrice'],16),"value":int(x['value'],16),"type":x.get('type'),
      "maxPriorityFee":int(x['maxPriorityFeePerGas'],16) if x.get('maxPriorityFeePerGas') else None,"input4":x['input'][:10],
      "logs":json.dumps([{"a":l['address'].lower(),"t":l['topics'],"d":l['data'],"i":int(l['logIndex'],16)} for l in r['logs']])}
def run():
    with ThreadPoolExecutor(4) as ex: return pd.DataFrame(list(ex.map(rec,txs)))
df=cached('receipts',run);print(len(df),df.block.nunique())
blks=sorted(set(df.block))
def bk(n):
    b=rpc('eth_getBlockByNumber',[hx(n),False])
    return {"block":n,"ts":int(b['timestamp'],16),"baseFee":int(b['baseFeePerGas'],16),"miner":b['miner'].lower(),"ntx":len(b['transactions']),"first_tx":b['transactions'][0] if b['transactions'] else None,"txs":json.dumps(b['transactions'])}
def run2():
    with ThreadPoolExecutor(4) as ex: return pd.DataFrame(list(ex.map(bk,blks)))
bd=cached('blocks',run2);print(len(bd))
