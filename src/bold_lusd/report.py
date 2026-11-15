from common import *
import numpy as np
OUT='/home/user/data/bold_lusd'
d=pd.read_parquet(RAW+'/tx_level.parquet')
p=pd.read_parquet(RAW+'/dex_prices.parquet')
W=12
P={}
for k,g in p.groupby('kind'): P[k]={int(b):(int(v,16) if v and v!='0x' else None) for b,v in zip(g.block,g.val)}
def price(tk,b):
    if tk=='BOLD':
        c=[]
        if P['curve_bold'].get(b) is not None: c.append(P['curve_bold'][b]/1e6)
        for k in('v3_bold','v3b_bold'):
            s=P[k].get(b)
            if s: c.append((s/2**96)**2*1e12)
        return min(c) if c else None
    dy=P['curve_lusd'].get(b);vp=P['vp3'].get(b)
    return dy/1e18*vp/1e18 if dy and vp else None
O=pd.read_parquet(RAW+'/lusd_oracle.parquet')
PO={int(b):int(v,16)/1e18 for b,v in zip(O[O.kind=='lusd_pricefeed'].block,O[O.kind=='lusd_pricefeed'].val)}
PM={int(b):1e12/((int(v,16)/2**96)**2) for b,v in zip(O[O.kind=='eth_univ3_slot0'].block,O[O.kind=='eth_univ3_slot0'].val)}
def edge(r,b):
    # LUSD: redeem pays ETH at PriceFeed price (oracle); sell at market ETH (UniV3 0.05% ETH/USDC); cost = LUSD curve price
    q=price('LUSD',b)
    if q is None or b not in PO or b not in PM: return None
    return (1-r.fee_rate)*PM[b]/PO[b]-q
def delay_lusd(r):
    B=r.block;e0=edge(r,B-1)
    if e0 is None: return np.nan,np.nan,np.nan
    if e0<=0: return 0,e0,0.0
    e=B-1
    for b in range(B-2,B-W-1,-1):
        q=edge(r,b)
        if q is None: break
        if q>0: e=b
        else: return B-e,e0,0.0
    return np.nan,e0,0.0
def delay(r):
    if r.token=='LUSD': return delay_lusd(r)
    thr=1-r.fee_rate;B=r.block
    pb=price(r.token,B-1)
    if pb is None: return np.nan,np.nan,np.nan
    if pb>=thr: return 0,pb,thr
    e=B-1
    for b in range(B-2,B-W-1,-1):
        q=price(r.token,b)
        if q is None: break
        if q<thr: e=b
        else: return B-e,pb,thr
    return np.nan,pb,thr   # below threshold for whole window -> unknown (>W)
res=[delay(r) if r['class']=='atomic_buy' else (np.nan,np.nan,np.nan) for _,r in d.iterrows()]
d['delay_blocks']=[x[0] for x in res];d['dex_price_prev_block']=[x[1] for x in res];d['threshold']=[x[2] for x in res]
d['gross_usd']=d.pnl_flows_usd+d.coinbase_usd   # after gas, before builder transfer
d['bal_imprecise']=~d.first_in_block
cols=['tx','block','ts','txi','ntx_block','from','to','n_events','attempted','redeemed','fee_usd','fee_rate','coll_out','coll_out_usd','coll_fee','gasUsed','effGasPrice_gwei','baseFee_gwei','gas_eth','base_fee_eth','priority_fee_eth','coinbase_eth','eth_usd','gas_usd','priority_usd','coinbase_usd','class','n_swaps','swap_venues','token_bought_dex','flows_gross_usd','pnl_flows_usd','pnl_bal_usd','bal_imprecise','flows_unvalued','bal_unvalued','gross_usd','delay_blocks','dex_price_prev_block','threshold']
for tk,fn in(('BOLD','redemptions_bold.csv'),('LUSD','redemptions_lusd.csv')):
    d[d.token==tk].sort_values(['block','txi'])[cols].to_csv(f'{OUT}/{fn}',index=False)
d.to_parquet(RAW+'/tx_level_final.parquet')
rows=[]
for tk in('BOLD','LUSD'):
    x=d[d.token==tk];tot_pos=x.pnl_flows_usd.clip(lower=0).sum();tot_gross=x.gross_usd.clip(lower=0).sum();tot_vol=x.redeemed.sum()
    for typ,key in(('contract','to'),('eoa','from')):
        for a,g in x.groupby(key):
            at=g[g['class']=='atomic_buy'];dl=at.delay_blocks.dropna()
            rows.append(dict(token=tk,group_type=typ,address=a,n_tx=len(g),n_atomic=len(at),redeemed=g.redeemed.sum(),net_pnl_flows_usd=g.pnl_flows_usd.sum(),net_pnl_bal_usd=g.pnl_bal_usd.sum(),
                gross_before_builder_tip_usd=g.gross_usd.sum(),coinbase_usd=g.coinbase_usd.sum(),gas_usd=g.gas_usd.sum(),
                share_tx=len(g)/len(x),share_volume=g.redeemed.sum()/tot_vol,share_pos_net_profit=g.pnl_flows_usd.clip(lower=0).sum()/tot_pos if tot_pos else np.nan,
                share_pos_gross_profit=g.gross_usd.clip(lower=0).sum()/tot_gross if tot_gross else np.nan,
                n_delay_known=len(dl),median_delay_blocks=dl.median() if len(dl) else np.nan,share_delay_le1=(dl<=1).mean() if len(dl) else np.nan,share_delay0=(dl==0).mean() if len(dl) else np.nan,
                n_contracts=g['to'].nunique() if typ=='eoa' else np.nan,n_eoas=g['from'].nunique() if typ=='contract' else np.nan))
R=pd.DataFrame(rows).sort_values(['token','group_type','share_pos_net_profit'],ascending=[True,True,False])
R['rank']=R.groupby(['token','group_type']).cumcount()+1
R.to_csv(f'{OUT}/redeemers.csv',index=False)
pd.set_option('display.width',300);pd.set_option('display.max_columns',40)
for tk in('BOLD','LUSD'):
    x=d[d.token==tk]
    print('=====',tk,'tx',len(x),'redeemed',x.redeemed.sum().round(),'net',x.pnl_flows_usd.sum().round(),'pos',x.pnl_flows_usd.clip(lower=0).sum().round(),'gross',x.gross_usd.sum().round(),'coinbase',x.coinbase_usd.sum().round(),'gas',x.gas_usd.sum().round(),'prio',x.priority_usd.sum().round())
    print(x.groupby('class').agg(n=('tx','size'),vol=('redeemed','sum'),net=('pnl_flows_usd','sum'),bal=('pnl_bal_usd','sum'),cb=('coinbase_usd','sum')).round(0))
    for typ in('contract','eoa'):
        print(R[(R.token==tk)&(R.group_type==typ)].head(5)[['address','n_tx','n_atomic','redeemed','net_pnl_flows_usd','net_pnl_bal_usd','gross_before_builder_tip_usd','coinbase_usd','share_tx','share_volume','share_pos_net_profit','share_pos_gross_profit','n_delay_known','median_delay_blocks','share_delay0','share_delay_le1']].round(3).to_string())
