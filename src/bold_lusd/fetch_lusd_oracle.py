from common import *
p=pd.read_parquet(RAW+'/dex_prices.parquet');lb=sorted(set(p[p.kind=='curve_lusd'].block))
PF='0x4c517D4e2C851CA76d7eC94B805269Df0f2201De';UV='0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640'
reqs=[];keys=[]
for b in lb:
    for k,to,s in(('lusd_pricefeed',PF,'fetchPrice()'),('eth_univ3_slot0',UV,'slot0()')):
        keys.append((k,b));reqs.append(("eth_call",[{"to":to,"data":sel(s)},hex(b)]))
def run():
    res=batch(reqs,chunk=40);return pd.DataFrame([{"kind":k,"block":b,"val":(res[i] or '')[:66] or None} for i,(k,b) in enumerate(keys)])
x=cached('lusd_oracle',run);print(len(x),x.val.isna().sum(),(x.val=='0x').sum())
print(x.head(4).to_string())
