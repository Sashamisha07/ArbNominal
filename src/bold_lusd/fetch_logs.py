from common import *
HEAD=int(rpc('eth_blockNumber',[]),16)
def blk_ts(n): return int(rpc('eth_getBlockByNumber',[hx(n),False])['timestamp'],16)
tH=blk_ts(HEAD); target=tH-90*86400
lo,hi=HEAD-700000,HEAD
while lo<hi:
    m=(lo+hi)//2
    if blk_ts(m)<target: lo=m+1
    else: hi=m
START=lo
json.dump({"head":HEAD,"head_ts":tH,"start":START,"start_ts":blk_ts(START)},open('/home/user/data/bold_lusd/raw/range.json','w'))
print(HEAD,START)
TMS_B={0:'0x7bcb64b2c9206a5b699ed43363f6f98d4776cf5a',1:'0xa2895d6a3bf110561dfe4b71ca539d84e1928b22',2:'0xb2b2abeb5c357a234363ff5d180912d319e3e19e'}
LUSD_TM='0xA39739EF8b0231DbFA0DcdA07d7e29faAbCf4bb2'
def mk(addr,sig):
    t=topic(sig)
    logs=getlogs(addr,[t],START,HEAD)
    return pd.DataFrame([{"address":l['address'].lower(),"block":int(l['blockNumber'],16),"tx":l['transactionHash'],"txi":int(l['transactionIndex'],16),"logi":int(l['logIndex'],16),"data":l['data']} for l in logs])
ev={}
ev['lusd']=cached('lusd_redemption_logs',lambda:mk(LUSD_TM,'Redemption(uint256,uint256,uint256,uint256)'))
parts=[]
for i,a in TMS_B.items():
    d=cached(f'bold_redemption_logs_branch{i}',lambda:mk(a,'Redemption(uint256,uint256,uint256,uint256,uint256,uint256)'));d['branch']=i;parts.append(d)
    print(i,len(d))
print('lusd',len(ev['lusd']))
