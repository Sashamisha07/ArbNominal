# Fetch (cached) auxiliary on-chain series needed for screening: oracle price at HS feUSD/WHYPE pool swap blocks; Curve feUSD/USDe marginal price at Curve event blocks; block headers
import sys
from lib import *
from prices import V3,V2,T_SWAP
CURVE='0xaa00bf46394774938922e282f6c4b07f5059651f'
HSW='0xc53f8ea77fad9a896440675d4e21abe50f40321f'
L=load_logs()
P=pd.read_parquet(f'{RAW}/pool_prices_from_logs.parquet')
# 1) oracle price (WHYPE branch) at blocks where HS feUSD/WHYPE pool swapped
fn=f'{RAW}/oracle_price_hswhype_blocks.parquet'
blocks=sorted(P[P.pool==HSW].block.unique())
if not os.path.exists(fn):
    def f(b):
        un,pr,red=tm_state(TMS['WHYPE'],b); return dict(block=b,P_whype=pr/1e18)
    pd.DataFrame(pmap(f,blocks,6)).to_parquet(fn); print('oracle done',len(blocks))
# 2) Curve marginal price (USDe per feUSD to buy: sell 100 USDe)
fn=f'{RAW}/curve_px.parquet'
cb=sorted(L[(L.address==CURVE)&(L.topic0=='0x8b3e96f2b889fa771c53c981b40daf005f63f637f1869f707052d15a3dd97140')].block.unique())
if not os.path.exists(fn):
    def g(b):
        r=call(CURVE,'get_dy(int128,int128,uint256)',w(1)+w(0)+w(100*E18),b)
        return dict(block=b,px_buy=100*E18/u(r))
    pd.DataFrame(pmap(g,cb,6)).to_parquet(fn); print('curve done',len(cb))
