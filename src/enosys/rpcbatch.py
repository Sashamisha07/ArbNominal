import sys,time,requests,threading;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
from common import RPCS
from concurrent.futures import ThreadPoolExecutor
_l=threading.local()
def sess():
    if not hasattr(_l,'s'): _l.s=requests.Session()
    return _l.s
def batch(reqs,tries=10):
    if len(reqs)>10: return [x for i in range(0,len(reqs),10) for x in batch(reqs[i:i+10],tries)]
    return _batch(reqs,tries)
def _batch(reqs,tries=10):
    """reqs: list of json-rpc dicts (<=10, public RPC batch limit). returns list of response dicts in order"""
    reqs=[dict(r,id=i) for i,r in enumerate(reqs)]
    last=None
    for att in range(tries):
        try:
            r=sess().post(RPCS[att%2],json=reqs,timeout=90).json()
            if isinstance(r,list) and len(r)==len(reqs):
                if any(isinstance(x.get('error'),dict) and x['error'].get('code') in (-32090,-32062,-32005) for x in r): last=r[0];time.sleep(1+att);continue
                m={x["id"]:x for x in r};return [m[i] for i in range(len(reqs))]
            last=r
        except Exception as e: last=str(e)
        time.sleep(0.5+att)
    raise RuntimeError("batch failed "+str(last)[:200])
def pmap(chunks,fn,workers=5):
    with ThreadPoolExecutor(workers) as ex: return list(ex.map(fn,chunks))
def ec(to,data,blk,frm=None,ov=None):
    p={"to":to,"data":data}
    if frm:p["from"]=frm
    q=[p,hex(int(blk))]
    if ov:q.append(ov)
    return {"jsonrpc":"2.0","method":"eth_call","params":q}
