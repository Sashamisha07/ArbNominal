from common import *
from concurrent.futures import ThreadPoolExecutor
r=pd.read_parquet(RAW+'/receipts.parquet'); b=pd.read_parquet(RAW+'/blocks.parquet').set_index('block')
DR=["https://eth.drpc.org"]
def flat(c,out):
    v=int(c.get('value','0x0'),16)
    if v>0 and not c.get('error'): out.append((c['from'].lower(),(c.get('to') or '').lower(),v,c.get('type')))
    for s in c.get('calls',[]) or []: flat(s,out)
def tr(t):
    for k in range(6):
        try:
            res=rpc('debug_traceTransaction',[t,{"tracer":"callTracer","tracerConfig":{"withLog":False}}],rpcs=DR,tries=2)
            out=[];flat(res,out)
            return {"tx":t,"ok":True,"err":None,"eth_calls":json.dumps(out)}
        except Exception as e:
            err=str(e)[:200]; time.sleep(3*(k+1))
    return {"tx":t,"ok":False,"err":err,"eth_calls":None}
def run():
    with ThreadPoolExecutor(3) as ex: return pd.DataFrame(list(ex.map(tr,list(r.tx))))
d=cached('traces_ethcalls',run);print(d.ok.value_counts())
