#!/usr/bin/env python3 -I
"""Read-only: inspect a Liquity-v2-style CollateralRegistry. usage: inspect_v2.py RPC REGISTRY"""
import json,sys,urllib.request,time
from Crypto.Hash import keccak
rpc,reg=sys.argv[1],sys.argv[2]
def sel(s): return keccak.new(digest_bits=256,data=s.encode()).hexdigest()[:8]
def call(to,sig,args=''):
    data='0x'+sel(sig)+args
    req=urllib.request.Request(rpc,json.dumps({"jsonrpc":"2.0","id":1,"method":"eth_call","params":[{"to":to,"data":data},"latest"]}).encode(),{'content-type':'application/json','user-agent':'curl/8'})
    try: r=json.load(urllib.request.urlopen(req,timeout=20))
    except Exception as e: return None
    return r.get('result') if r.get('result') not in (None,'0x') else None
def w(h,i): return int(h[2+64*i:2+64*(i+1)],16)
def addr(h): return '0x'+h[-40:]
def s(h):
    try:
        n=w(h,1); return bytes.fromhex(h[2+128:2+128+2*n]).decode()
    except: return h
out={}
n=call(reg,'totalCollaterals()'); print('totalCollaterals',w(n,0) if n else None)
b=call(reg,'boldToken()'); tok=addr(b) if b else None; print('boldToken',tok)
if tok:
    print('symbol',s(call(tok,'symbol()') or '0x'),'supply',(w(call(tok,'totalSupply()'),0)/1e18) if call(tok,'totalSupply()') else None)
for f in ('baseRate()','lastFeeOperationTime()','getRedemptionRate()','getRedemptionRateWithDecay()'):
    h=call(reg,f); print(f, w(h,0) if h else None)
print('now',int(time.time()))
for i in range(w(n,0) if n else 0):
    tm=call(reg,'getTroveManager(uint256)',f'{i:064x}'); tm=addr(tm) if tm else None
    t=call(reg,'getToken(uint256)',f'{i:064x}'); t=addr(t) if t else None
    sym=None
    if t:
        h=call(t,'symbol()'); sym=s(h) if h else None
    u=call(tm,'getUnbackedPortionPriceAndRedeemability()')
    sd=call(tm,'shutdownTime()')
    deb=call(tm,'getEntireBranchDebt()')
    print(i,sym,t,'TM',tm,'unbacked',w(u,0)/1e18 if u else None,'price',w(u,1)/1e18 if u else None,'redeemable',w(u,2) if u else None,'shutdownTime',w(sd,0) if sd else None,'branchDebt',w(deb,0)/1e18 if deb else None)
