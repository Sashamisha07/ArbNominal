import requests, time, json, os, sys
sys.path.insert(0,'/home/user/src/census')
from keccak import sel as _sel
# NOTE: rpc.hyperliquid.xyz/evm is NOT an archive node (old-block eth_call/getBalance return latest-ish state, getLogs on old blocks times out).
# rpc.purroofgroup.com is a true archive (verified: distinct historic balances, getLogs 100k-block range). drpc/hyperlend are fallbacks.
RPCS=['https://rpc.purroofgroup.com','https://rpc.hyperlend.finance','https://hyperliquid.drpc.org']
RPC=RPCS[0]
RAW='/home/user/data/feusd/raw'
OUT='/home/user/data/feusd'
CR='0x9de1e57049c475736289cb006212f3e1dce4711b'
FEUSD='0x02c6a2fA58cC01A18B8D9E00eA48d65E4dF26c70'
_s=requests.Session()
def rpc(method,params,retries=8):
    err=None
    for i in range(retries):
        try:
            r=_s.post(RPCS[i%len(RPCS)] if i>=3 else RPC,json={"jsonrpc":"2.0","id":1,"method":method,"params":params},timeout=60)
            if r.status_code!=200: raise Exception(r.status_code)
            j=r.json()
            if 'error' in j:
                if 'revert' in str(j['error']).lower(): return {'error':j['error']}
                raise Exception(j['error'])
            return j['result']
        except Exception as e:
            err=e; time.sleep(min(2**i*0.5,20))
    raise Exception(f'rpc fail {method} {err}')
def ethcall(to,data,block='latest'):
    b=block if isinstance(block,str) else hex(block)
    return rpc('eth_call',[{'to':to,'data':data},b])
def call(to,sig,args='',block='latest'):
    return ethcall(to,_sel(sig)+args,block)
def w(x): return format(x,'064x') if x>=0 else format(x+2**256,'064x')
def a(addr): return addr.lower().replace('0x','').rjust(64,'0')
def u(h,i=0): return int(h[2+64*i:2+64*(i+1)],16)
def addr(h,i=0): return '0x'+h[2+64*i+24:2+64*(i+1)]
def blk(n): return rpc('eth_getBlockByNumber',[hex(n),False])
def latest(): return int(rpc('eth_blockNumber',[]),16)
