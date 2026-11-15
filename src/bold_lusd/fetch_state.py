from common import *
import json
r=pd.read_parquet(RAW+'/receipts.parquet')
T=topic('Transfer(address,address,uint256)')
PROTO={'0xf949982b91c8c61e952b3ba942cbbfaef5386684','0x7bcb64b2c9206a5b699ed43363f6f98d4776cf5a','0xa2895d6a3bf110561dfe4b71ca539d84e1928b22','0xb2b2abeb5c357a234363ff5d180912d319e3e19e','0xa39739ef8b0231dbfa0dcda07d7e29faabcf4bb2'}
def pad(a): return a[2:].lower().rjust(64,'0')
calls=set(); prices=set()
for _,x in r.iterrows():
    B=x.block
    A=[x['from']]+([x.to] if x.to and x.to not in PROTO else [])
    toks=set()
    for l in json.loads(x.logs):
        if l['t'] and l['t'][0]==T and len(l['t'])==3:
            f='0x'+l['t'][1][-40:];t='0x'+l['t'][2][-40:]
            if f in A or t in A: toks.add(l['a'])
    for b in (B-1,B):
        for a in A:
            calls.add(('eth',a,'',b))
            for tk in toks: calls.add(('erc20',a,tk,b))
    prices.add(B)
print(len(calls),len(prices))
reqs=[];keys=[]
for k,a,tk,b in sorted(calls):
    keys.append((k,a,tk,b))
    reqs.append(("eth_getBalance",[a,hex(b)]) if k=='eth' else ("eth_call",[{"to":tk,"data":"0x70a08231"+pad(a)},hex(b)]))
CL='0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419';WST='0x7f39C581F595B53c5cb19bD0b3f8dA6c935E2Ca0';RETH='0xae78736Cd615f374D3085123A210448E74Fc6393'
pk=[]
for b in sorted(prices):
    for nm,to,s in (('cl_eth',CL,'latestAnswer()'),('wst_per',WST,'stEthPerToken()'),('reth_rate',RETH,'getExchangeRate()')):
        pk.append((nm,b));reqs.append(("eth_call",[{"to":to,"data":sel(s)},hex(b)]))
print(len(reqs))
def run():
    res=batch(reqs)
    rows=[]
    for i,(k,a,tk,b) in enumerate(keys): rows.append({"kind":k,"addr":a,"token":tk,"block":b,"val":res[i]})
    for j,(nm,b) in enumerate(pk): rows.append({"kind":nm,"addr":"","token":"","block":b,"val":res[len(keys)+j]})
    return pd.DataFrame(rows)
d=cached('state_calls',run);print(len(d),d.val.isna().sum())
