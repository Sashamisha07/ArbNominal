from common import *
d=pd.read_parquet(RAW+'/tx_level.parquet')
W=12
def w(i): return hex(i)[2:].rjust(64,'0')
CV_B='0xefc6516323fbd28e80b85a497b65a86243a54b3e';V3_B='0x1e4dbb639ebbf725fd243a6190df5440ee38740e';V3b_B='0x82ccbb91c69e75037bb972f28cc01e704e325362'
CV_L='0xEd279fDD11cA84bEef15AF5D39BB4d4bEE23F0cA';POOL3='0xbEbc44782C7dB0a1A60Cb6fe97d0b483032FF1C7'
bb=sorted({b for B in d[d.token=='BOLD'].block for b in range(B-W,B+1)})
lb=sorted({b for B in d[d.token=='LUSD'].block for b in range(B-W,B+1)})
reqs=[];keys=[]
def add(kind,b,to,data): keys.append((kind,b));reqs.append(("eth_call",[{"to":to,"data":data},hex(b)]))
for b in bb:
    add('curve_bold',b,CV_B,sel('get_dy(int128,int128,uint256)')+w(0)+w(1)+w(10**18))
    add('v3_bold',b,V3_B,sel('slot0()'))
    add('v3b_bold',b,V3b_B,sel('slot0()'))
for b in lb:
    add('curve_lusd',b,CV_L,sel('get_dy(int128,int128,uint256)')+w(0)+w(1)+w(10**18))
    add('vp3',b,POOL3,sel('get_virtual_price()'))
print(len(bb),len(lb),len(reqs))
def run():
    res=batch(reqs,chunk=40)
    return pd.DataFrame([{"kind":k,"block":b,"val":(res[i] or '')[:66] or None} for i,(k,b) in enumerate(keys)])
p=cached('dex_prices',run);print(len(p),p.val.isna().sum())
