# Step 2 aggregation: redemptions.csv, redeemers.csv, episodes.csv (with capture columns), summary prints.
import json
from lib import *
import episodes
def main():
    D=pd.read_parquet(f'{OUT}/step2_flows.parquet')
    B=pd.read_parquet(f'{RAW}/step2_balance_diffs.parquet')
    D=D.merge(B,on='txhash',how='left')
    D['pnl_gross_flow_usd']=D.flow_gross_usd
    # atomic = feUSD acquired inside the same tx (feUSD Transfer into the bot set S from an address outside S, other than mint 0x0)
    RL=pd.read_parquet(f'{RAW}/redemption_receipt_logs.parquet'); RL=RL[(RL.address==FEUSD.lower())&(RL.topic0=='0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef')]
    Sm=dict(zip(D.txhash,D.S.apply(lambda s:set(json.loads(s)))))
    bought=set()
    for t in RL.itertuples():
        p=t.topics.split('|'); fr='0x'+p[1][-40:]; to='0x'+p[2][-40:]
        if to in Sm[t.txhash] and fr not in Sm[t.txhash] and fr!='0x'+'0'*40: bought.add(t.txhash)
    D['atomic_flashloan']=D.atomic; D['atomic']=D.txhash.isin(bought)|D.atomic_flashloan
    D['method_diff_usd']=D.pnl_bal_usd-D.pnl_flow_usd
    # same-block contamination flag for method (b)
    D['shared_block']=D.duplicated(['block','frm'],keep=False)|D.duplicated(['block','to'],keep=False)
    E,pr,R=episodes.build()
    # capture: redemption tx with block in [start_block, next_event_block] (the redemption itself is a CR event that ends the episode)
    E['captured']=False;E['capture_tx']=None;E['capture_delay_blocks']=np.nan;E['capturer_eoa']=None;E['capture_redeemed']=np.nan;E['capture_pnl_flow_usd']=np.nan
    D['episode_id']=np.nan;D['delay_blocks']=np.nan
    for i,e in E.iterrows():
        hi=e.next_event_block if e.next_event_block==e.next_event_block and e.next_event_block is not None else e.end_block+10**6
        m=D[(D.block>=e.start_block)&(D.block<=hi)].sort_values(['block','txindex'])
        if len(m):
            f=m.iloc[0]
            E.loc[i,['captured','capture_tx','capture_delay_blocks','capturer_eoa','capture_redeemed','capture_pnl_flow_usd']]=[True,f.txhash,f.block-e.start_block,f.frm,f.redeemed,f.pnl_flow_usd]
            D.loc[m.index,'episode_id']=e.episode_id; D.loc[m.index,'delay_blocks']=m.block-e.start_block
    # pre-state profitable? (end of block-1 state inside an episode) -> else redemption was in-block back-run or not arbitrage at end-of-block granularity
    ev=pr.index.values
    def prev_prof(b):
        j=np.searchsorted(ev,b)-1   # last event block strictly before b
        return bool(j>=0 and pr.iloc[j]>0)
    D['prestate_profitable']=D.block.apply(prev_prof)
    D.to_csv(f'{OUT}/redemptions.csv',index=False)
    E.to_csv(f'{OUT}/episodes.csv',index=False)
    g=D.groupby(['frm','to']).agg(n_tx=('txhash','size'),atomic_share=('atomic','mean'),redeemed_feusd=('redeemed','sum'),median_redeemed=('redeemed','median'),
        pnl_flow_usd=('pnl_flow_usd','sum'),pnl_bal_usd=('pnl_bal_usd','sum'),gas_usd=('gas_usd','sum'),median_prio_gwei=('prio',lambda s:s.median()/1e9),
        in_episode=('episode_id',lambda s:s.notna().sum()),median_delay=('delay_blocks','median'),first_block=('block','min'),last_block=('block','max')).reset_index()
    g['share_tx']=g.n_tx/g.n_tx.sum(); pos=g.pnl_flow_usd.clip(lower=0); g['share_pos_pnl_flow']=pos/pos.sum()
    g=g.sort_values('pnl_flow_usd',ascending=False); g.to_csv(f'{OUT}/redeemers.csv',index=False)
    pd.set_option('display.width',250);pd.set_option('display.max_columns',30)
    print(g.head(12).to_string())
    print('methods: corr',D[['pnl_flow_usd','pnl_bal_usd']].corr().iloc[0,1],'median |diff|',D.method_diff_usd.abs().median(),'n |diff|>0.05',(D.method_diff_usd.abs()>0.05).sum(),'shared_block',D.shared_block.sum())
    print('tot pnl flow',D.pnl_flow_usd.sum(),'bal',D.pnl_bal_usd.sum(),'atomic',D.atomic.sum(),'gas tot',D.gas_usd.sum())
    print('excluding 50k direct', D[D.atomic].pnl_flow_usd.sum(), D[D.atomic].pnl_bal_usd.sum())
    print('episodes',len(E),'captured',E.captured.sum(),'profit share captured',E[E.captured].peak_profit_usd.sum()/E.peak_profit_usd.sum())
    print('delay',E.capture_delay_blocks.describe())
    print('top10 captured',E.nlargest(10,'peak_profit_usd')[['episode_id','peak_profit_usd','captured','capture_delay_blocks','capturer_eoa']])
    print('redemptions in episode',D.episode_id.notna().sum(),'prestate profitable',D.prestate_profitable.sum())
    print('capturer of episodes',E[E.captured].groupby('capturer_eoa').agg(n=('episode_id','size'),usd=('peak_profit_usd','sum')))
    unc=E[~E.captured]; print('uncaptured',len(unc),unc.peak_profit_usd.sum(),unc.peak_profit_usd.describe())
    print('uncaptured dur blocks',(unc.end_block-unc.start_block).describe())
if __name__=='__main__': main()
