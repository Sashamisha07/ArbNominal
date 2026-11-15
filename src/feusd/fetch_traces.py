# native-value transfers inside redemption txs (debug_traceTransaction callTracer) -> raw parquet. coinbase on HyperEVM = 0x0 (header miner), so direct coinbase payments are checked as value sent to 0x0.
from lib import *
import json
R=pd.read_parquet(f'{RAW}/redemption_receipts.parquet')
def walk(c,out):
    v=int(c.get('value','0x0'),16)
    if v>0: out.append((c['from'].lower(),(c.get('to') or '').lower(),v))
    for s in c.get('calls',[]) or []: walk(s,out)
def f(h):
    r=rpc('debug_traceTransaction',[h,{'tracer':'callTracer'}])
    out=[]; walk(r,out) if isinstance(r,dict) and 'from' in r else None
    return dict(txhash=h,native=json.dumps(out),err=None if isinstance(r,dict) and 'from' in r else str(r)[:100])
if __name__=='__main__':
    fn=f'{RAW}/redemption_native_transfers.parquet'
    res=pmap(f,list(R.txhash),3)
    pd.DataFrame(res).to_parquet(fn); print(len(res),sum(1 for r in res if r['err']))
