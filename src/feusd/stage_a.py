# Stage A: screening. For every swap/exchange event block in a buy pool, marginal margin of buy->redeem->sell at the post-event price, using a best-case rate (floor only) and zero sale cost. Candidates = margin > -SLACK.
from lib import *
CURVE='0xaa00bf46394774938922e282f6c4b07f5059651f'; HSW='0xc53f8ea77fad9a896440675d4e21abe50f40321f'
POOLS={ # pool: (group, fee, label)
 '0x44a59f7859f199768e585133e0a5ab2da1350600':('A',0.0001,'PX feUSD/USDT0 0.01%'),
 '0x7d31b4a859d73532741cf19153cafe2c21ef03c4':('A',0.0001,'HS feUSD/USDT0 0.01%'),
 HSW:('W',0.003,'HS feUSD/WHYPE 0.3%'),
 '0x2effc5cb7ca6a299cc68b79c5e21dd3d4f29c585':('UB',0.0001,'HS feUSD/USDHL 0.01%'),
 CURVE:('UB',0.0001,'Curve feUSD/USDe')}   # Curve fee 0.01% (fee()=1e6 of 1e10)
SLACK=0.0015
def run():
    P=pd.read_parquet(f'{RAW}/pool_prices_from_logs.parquet')
    rows=[]
    O=pd.read_parquet(f'{RAW}/oracle_price_hswhype_blocks.parquet').set_index('block').P_whype
    C=pd.read_parquet(f'{RAW}/curve_px.parquet')
    for pool,(g,fee,lab) in POOLS.items():
        if pool==CURVE:
            d=C.rename(columns={'px_buy':'px'}); d['pool']=pool; d['px_pool']=d.px   # px_buy already includes pool fee
            d['px_eff']=d.px
        else:
            d=P[P.pool==pool].groupby('block',as_index=False).last()[['block','px_q']]
            d['pool']=pool
            if g=='W': d['px_usd']=d.px_q*d.block.map(O); d['px_eff']=d.px_usd/(1-fee)
            else: d['px_eff']=d.px_q/(1-fee)
        d['group']=g;d['label']=lab
        d['m_max']=(1-0.005)/d.px_eff-1
        d['px_native']=d.px_q if 'px_q' in d else np.nan
        rows.append(d[['block','pool','group','label','px_eff','m_max','px_native']])
    A=pd.concat(rows,ignore_index=True)
    A.to_parquet(f'{RAW}/stage_a_all.parquet')
    return A
if __name__=='__main__':
    A=run()
    print(A.groupby('label').size())
    c=A[A.m_max>-SLACK]
    print(c.groupby('label').agg(n=('block','size'),blocks=('block','nunique')))
    print('candidate blocks',c.block.nunique(), 'with m_max>0',A[A.m_max>0].block.nunique())
    print(A[A.m_max>0].groupby('label').size())
