from common import *
r=pd.read_parquet(RAW+'/receipts.parquet');bs=sorted(set(r.block))
BTC='0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c';POOL3='0xbEbc44782C7dB0a1A60Cb6fe97d0b483032FF1C7'
reqs=[];keys=[]
for b in bs:
    for nm,to,s in (('cl_btc',BTC,'latestAnswer()'),('vp_3crv',POOL3,'get_virtual_price()')):
        keys.append((nm,b));reqs.append(("eth_call",[{"to":to,"data":sel(s)},hex(b)]))
def run():
    res=batch(reqs);return pd.DataFrame([{"kind":k,"addr":"","token":"","block":b,"val":res[i]} for i,(k,b) in enumerate(keys)])
d=cached('state_calls2',run);print(len(d),d.val.isna().sum(),d.val.iloc[:2].tolist())
