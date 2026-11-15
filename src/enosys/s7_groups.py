import pandas as pd,numpy as np
R='/home/user/arbnominal/data/enosys/raw/';O='/home/user/arbnominal/data/enosys/'
t=pd.read_parquet(R+'tx_analysis.parquet')
def grp(key,name):
    g=t.groupby(key)
    d=g.agg(tx_count=('tx','count'),first_block=('block','min'),last_block=('block','max'),volume_cdp=('cdp_redeemed','sum'),gas_usd=('gas_usd','sum'),
        flow_net_usd=('flow_net_usd','sum'),bal_net_usd=('bal_pnl_net_usd','sum'),atomic_txs=('atomic','sum'),
        flow_pos_tx_sum=('flow_net_usd',lambda s:s[s>0].sum()),flow_neg_tx_sum=('flow_net_usd',lambda s:s[s<0].sum()),win_rate=('flow_net_usd',lambda s:(s>0).mean())).reset_index().rename(columns={key:'address'})
    d['kind']=name
    for c in ['flow_net_usd','bal_net_usd']:
        pos=d[c].clip(lower=0);d[f'{c}_share_of_positive']=pos/pos.sum() if pos.sum()>0 else np.nan
    d['flow_posTx_share']=d.flow_pos_tx_sum/d.flow_pos_tx_sum.sum()
    return d.sort_values('flow_net_usd',ascending=False)
e=grp('frm','EOA');c=grp('to','contract')
out=pd.concat([e,c]);out.to_csv(O+'redeemers.csv',index=False)
pd.set_option('display.width',250,'display.max_columns',30)
for d in (e,c): print(d.head(8)[['kind','address','tx_count','volume_cdp','flow_net_usd','bal_net_usd','flow_net_usd_share_of_positive','bal_net_usd_share_of_positive','flow_posTx_share']].to_string())
print(len(e),len(c))
print("tx level: pos sum",t.flow_net_usd[t.flow_net_usd>0].sum(),"neg",t.flow_net_usd[t.flow_net_usd<0].sum(),"win",(t.flow_net_usd>0).mean())
print(t.groupby('atomic_label')[['flow_net_usd','bal_pnl_net_usd','cdp_redeemed','gas_usd']].sum())
