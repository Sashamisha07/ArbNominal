import requests,time,json,os,sys
sys.path.insert(0,'/home/user/src/census')
from keccak import keccak256,sel
import pandas as pd
RAW='/home/user/data/bold_lusd/raw'
RPCS=["https://gateway.tenderly.co/public/mainnet","https://eth.drpc.org","https://eth-mainnet.public.blastapi.io","https://rpc.mevblocker.io","https://ethereum-rpc.publicnode.com"]
S=requests.Session()
def rpc(method,params,rpcs=None,tries=3):
    last=None
    for u in (rpcs or RPCS):
        for i in range(tries):
            try:
                r=S.post(u,json={"jsonrpc":"2.0","id":1,"method":method,"params":params},timeout=60)
                j=r.json()
                if 'result' in j and j['result'] is not None: return j['result']
                last=(u,j.get('error') or j); 
                if j.get('error') and any(s in str(j['error']).lower() for s in ('range','limit','too many','exceed','large')): break
                if j.get('error') and 'not supported' in str(j['error']).lower() or 'does not exist' in str(j['error']).lower() or 'method' in str(j['error']).lower(): break
            except Exception as e: last=(u,str(e)[:100])
            time.sleep(1.5*(i+1))
    raise RuntimeError(f"{method} failed {last}")
def topic(sig): return '0x'+keccak256(sig.encode()).hex()
def hx(n): return hex(n)
def getlogs(addr,topics,a,b,step=100000):
    out=[];s=a
    while s<=b:
        e=min(s+step-1,b)
        try:
            r=rpc('eth_getLogs',[{"address":addr,"topics":topics,"fromBlock":hx(s),"toBlock":hx(e)}])
            out+=r;s=e+1
        except RuntimeError as ex:
            if step<=500: raise
            step//=4
    return out
def cached(name,fn):
    p=f"{RAW}/{name}.parquet"
    if os.path.exists(p): return pd.read_parquet(p)
    df=fn(); df.to_parquet(p); return df
def u256(h): return int(h,16)

BRPCS=["https://eth-mainnet.public.blastapi.io","https://rpc.mevblocker.io"]
def batch(reqs,chunk=40,rpcs=None):
    """reqs: list of (method,params). returns list of results (None on failure)."""
    rpcs=rpcs or BRPCS
    out=[None]*len(reqs)
    def do(lo):
        sub=reqs[lo:lo+chunk]
        for att in range(8):
            u=rpcs[att%len(rpcs)]
            try:
                r=S.post(u,json=[{"jsonrpc":"2.0","id":i,"method":m,"params":p} for i,(m,p) in enumerate(sub)],timeout=90)
                j=r.json()
                if isinstance(j,list):
                    for x in j:
                        if 'result' in x: out[lo+x['id']]=x['result']
                    if all(out[lo+i] is not None for i in range(len(sub))): return
                    # failed items: retry only those via single-call fallback
                    for i in range(len(sub)):
                        if out[lo+i] is None:
                            try: out[lo+i]=rpc(sub[i][0],sub[i][1])
                            except Exception: pass
                    return
            except Exception: pass
            time.sleep(2*(att+1))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex: list(ex.map(do,range(0,len(reqs),chunk)))
    return out
