import sys,json;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
from common import *
def blk(n): 
    b=rpc("eth_getBlockByNumber",[hex(n),False]); return int(b["timestamp"],16)
head=int(rpc("eth_blockNumber",[]),16); th=blk(head)
target=th-90*86400
lo,hi=1,head
while lo<hi:
    m=(lo+hi)//2
    if blk(m)<target: lo=m+1
    else: hi=m
print(json.dumps({"head":head,"head_ts":th,"start_block":lo,"start_ts":blk(lo),"target_ts":target}))
json.dump({"head":head,"head_ts":th,"start_block":lo,"start_ts":blk(lo),"target_ts":target},open('/home/user/arbnominal/data/enosys/raw/range.json','w'))
