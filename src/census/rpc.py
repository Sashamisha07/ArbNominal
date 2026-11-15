import requests
from Crypto.Hash import keccak
def sel(sig): return keccak.new(digest_bits=256,data=sig.encode()).hexdigest()[:8]
def call(rpc,to,sig,args=""):
    r=requests.post(rpc,json={"jsonrpc":"2.0","id":1,"method":"eth_call","params":[{"to":to,"data":"0x"+sel(sig)+args},"latest"]},timeout=30).json()
    return r.get("result") or r.get("error")
def u(h): 
    try:return int(h,16)
    except: return h
