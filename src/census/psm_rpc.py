import requests
from keccak import sel
RPC={'eth':'https://ethereum-rpc.publicnode.com','base':'https://mainnet.base.org','arbitrum':'https://arb1.arbitrum.io/rpc'}
def c(net,to,sig,args=''):
    try:
        r=requests.post(RPC[net],json={'jsonrpc':'2.0','id':1,'method':'eth_call','params':[{'to':to,'data':sel(sig)+args},'latest']},timeout=20).json()
        return r.get('result') or str(r.get('error'))[:80]
    except Exception as e:return 'ERR'
def code(net,a):
    return len(requests.post(RPC[net],json={'jsonrpc':'2.0','id':1,'method':'eth_getCode','params':[a,'latest']},timeout=20).json().get('result','0x'))//2-1
def addrs(h):
    h=h[2:];return ['0x'+h[i+24:i+64] for i in range(0,len(h),64)]
def sym(net,a):
    r=c(net,a,'symbol()')
    try:
        b=bytes.fromhex(r[2:]);return b[64:64+int.from_bytes(b[32:64],'big')].decode() if len(b)>64 else b.rstrip(b'\0').decode()
    except:return r
def i(h,k=0):return int(h[2+64*k:66+64*k],16)
