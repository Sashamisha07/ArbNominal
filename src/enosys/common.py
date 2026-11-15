import requests,json,time,sys
sys.path.insert(0,'/home/user/arbnominal/src/census')
from keccak import sel,keccak256
RPCS=["https://rpc.ankr.com/flare","https://flare.public-rpc.com","https://flare.rpc.thirdweb.com"]
CR="0x9474206bc035d03d142264fd9913d1d51246d3ac"
CDP="0x6Cd3a5Ba46FA254D4d2E3C2B37350ae337E94a0F"
S=requests.Session()
def rpc(method,params,tries=6):
    last=None
    for i in range(tries):
        u=RPCS[i%len(RPCS)]
        try:
            r=S.post(u,json={"jsonrpc":"2.0","id":1,"method":method,"params":params},timeout=60).json()
            if "result" in r: return r["result"]
            last=r.get("error")
        except Exception as e: last=str(e)
        time.sleep(0.5*(i+1))
    raise RuntimeError(f"{method} failed: {last}")
def call(to,sig,args="",block="latest"):
    return rpc("eth_call",[{"to":to,"data":"0x"+sel(sig)[2:]+args},block])
def topic(sig): return '0x'+keccak256(sig.encode()).hex()
def pad(a): return a.lower().replace("0x","").rjust(64,"0")
