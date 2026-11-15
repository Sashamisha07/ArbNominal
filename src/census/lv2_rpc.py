import requests
from Crypto.Hash import keccak
RPC={'eth':'https://ethereum-rpc.publicnode.com','arbitrum':'https://arb1.arbitrum.io/rpc','hyperevm':'https://rpc.hyperliquid.xyz/evm','avax':'https://api.avax.network/ext/bc/C/rpc','sonic':'https://rpc.soniclabs.com','scroll':'https://rpc.scroll.io','berachain':'https://rpc.berachain.com','swellchain':'https://swell.drpc.org','base':'https://mainnet.base.org'}
def sel(s): return keccak.new(digest_bits=256,data=s.encode()).hexdigest()[:8]
def call(net,to,sig,args=''):
    r=requests.post(RPC[net],json={'jsonrpc':'2.0','id':1,'method':'eth_call','params':[{'to':to,'data':'0x'+sel(sig)+args},'latest']},timeout=30).json()
    return r.get('result') or r.get('error')
def addr(h): return '0x'+h[-40:] if isinstance(h,str) and h.startswith('0x') and len(h)>=42 else None
def num(h):
    try: return int(h,16)
    except: return float('nan')
def code(net,a):
    return requests.post(RPC[net],json={'jsonrpc':'2.0','id':1,'method':'eth_getCode','params':[a,'latest']},timeout=30).json().get('result','')
