"""Independent completeness check: count CollateralRegistry events (topic 0xc454ee9b, emitted once per redeemCollateral call) over the whole range, compare with FXRP Redemption events (FXRP always in the redeemed set)."""
import sys,json;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
from common import *
R=json.load(open('/home/user/arbnominal/data/enosys/raw/range.json'))
n=0;txs=set();a=R["start_block"]
while a<=R["head"]:
    b=min(a+499999,R["head"])
    for l in rpc("eth_getLogs",[{"fromBlock":hex(a),"toBlock":hex(b),"address":CR,"topics":["0xc454ee9b76c52f782a256af821b857ca6e125d1e3333bcede402fec2bed9600c"]}]): n+=1;txs.add(l["transactionHash"])
    a=b+1
import pandas as pd
ev=pd.read_parquet('/home/user/arbnominal/data/enosys/raw/redemption_events.parquet')
print("CR events",n,"unique tx",len(txs),"| TM-event txs",ev.tx.nunique(),"| tx sets equal:",txs==set(ev.tx),"| only in CR",len(txs-set(ev.tx)),"only in TM",len(set(ev.tx)-txs))
