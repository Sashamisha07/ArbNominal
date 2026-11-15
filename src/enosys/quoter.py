"""Historical swap quotes by calling the REAL pool contract at a block via eth_call (read-only simulation, no tx).
Enosys pools call back the swapper (selector 8ae6e750). eth_call `from` = X where X gets tiny code via state override:
    60406004600037 60406000fd   = copy calldata[4:68] (amount0Delta, amount1Delta) to memory and REVERT with it.
pool.swap(...) bubbles that revert, so the error data = exact (amount0Delta, amount1Delta) of the swap at that block state,
computed by the pool's own code (ticks, liquidity, fee, protocol fee). Nothing is paid, nothing is sent.
(An attempt to re-point a canonical QuoterV2 by patching factory/init-hash/callback selector reverted with 'Unexpected error'; abandoned.)"""
import sys,time;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
from common import *
X="0x00000000000000000000000000000000000c0de1"
XCODE="0x6040600460003760406000fd"
MINP=4295128740;MAXP=1461446703485210103287273052203988822378723970341
SWAP=sel("swap(address,bool,int256,uint160,bytes)")[2:]
def swap_req(pool,zero_for_one,amt_in,blk,i=0):
    lim=MINP if zero_for_one else MAXP
    d=SWAP+pad(X)+pad("0x%x"%(1 if zero_for_one else 0))+hex(int(amt_in))[2:].rjust(64,"0")+hex(lim)[2:].rjust(64,"0")+hex(0xa0)[2:].rjust(64,"0")+"0"*64
    return {"jsonrpc":"2.0","id":i,"method":"eth_call","params":[{"from":X,"to":pool,"data":"0x"+d},hex(int(blk)) if not isinstance(blk,str) else blk,{X:{"code":XCODE}}]}
def _s(h):
    v=int(h,16);return v-(1<<256) if v>=1<<255 else v
def parse(x):
    """-> (amount0Delta, amount1Delta) or None"""
    e=x.get("error")
    if e and isinstance(e.get("data"),str) and len(e["data"])==2+128:
        d=e["data"][2:];return _s(d[:64]),_s(d[64:])
    return None
def run(reqs,tries=8,chunk=50):
    out=[None]*len(reqs)
    for s in range(0,len(reqs),chunk):
        part=[dict(r,id=k) for k,r in enumerate(reqs[s:s+chunk])]
        for att in range(tries):
            try:
                r=S.post(RPCS[att%len(RPCS)],json=part,timeout=120).json()
                if isinstance(r,list) and len(r)==len(part):
                    for x in r: out[s+x["id"]]=parse(x)
                    break
            except Exception: pass
            time.sleep(1+att)
        else: raise RuntimeError("batch failed")
    return out
