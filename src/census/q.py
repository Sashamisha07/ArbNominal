from rpc import *
from keccak import sel
import sys
def dec(h):
    try:
        if not h.startswith('0x') or len(h)<4:return h
        b=bytes.fromhex(h[2:])
        if len(b)>=64 and u(h[2:66])==32:
            n=u(h[66:130]);return b[64:64+n].decode(errors='ignore')
        if len(b)==32:
            v=int(h,16);return str(v) if v>2**160 or v<2**160 else hex(v)
        return h
    except:return h
def q(net,a,sig,args=''):
    return call(net,a,sel(sig)+args)
if __name__=='__main__':
    net,a=sys.argv[1],sys.argv[2]
    for s in sys.argv[3:]:
        r=q(net,a,s);print(s,dec(r) if 'ymbol' in s or 'name' in s else r[:140])
