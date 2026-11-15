"""Step-1 / 6: top-10 phantom check against real swaps in neighbouring blocks, step-2 match details (who reacts), unclaimed-episode reasons, monthly net of atomic tx.
Outputs data/enosys/top10_check.csv, step1_match.json"""
import sys,json;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
import pandas as pd,numpy as np
D='/home/user/arbnominal/data/enosys/';R=D+'raw/'
ep=pd.read_csv(D+'episodes.csv');rd=pd.read_csv(D+'redemptions.csv');sw=pd.read_parquet(R+'cdp_pool_swaps.parquet');S=pd.read_parquet(R+'screen.parquet')
sw=sw[sw.pool=='CDP/USDT0'].copy();sw['px']=(sw.sqrtP.astype(float)/2**96)**2*1e12;sw['cdp']=sw.amount0.astype(float)/1e18
out={}
# ---- top-10 check
rows=[]
for _,e in ep.sort_values('profit_net_usd',ascending=False).head(10).iterrows():
    a,b=int(e.start_block),int(e.end_block)
    pre=S[S.block<a].tail(1);post=S[(S.block>b)].head(1)
    w=sw[(sw.block>=a)&(sw.block<=b+3)];buys=w[w.cdp<0];sells=w[w.cdp>0]
    rt=rd[(rd.block>=a)&(rd.block<=b+1)]
    nb=sw[(sw.block>=b+1)&(sw.block<=b+3)]
    rows.append(dict(ep=int(e.ep),start=a,end=b,n_blocks=int(e.n_prof_blocks),best_block=int(e.best_block),x_cdp=round(e.best_x_cdp),model_net_usd=round(e.profit_net_usd,2),rate=round(e.rate,5),px_at_start=round(S[S.block==a].px_cdp.iloc[0],5),
      px_next_state_after_end=round(post.px_cdp.iloc[0],5) if len(post) else None,margin_next_state=round(post.margin.iloc[0],5) if len(post) else None,
      real_cdp_pool_buys_in_window=len(buys),real_cdp_bought=round(-buys.cdp.sum(),1),real_cdp_sold_into_pool=round(sells.cdp.sum(),1),swaps_b1_b3=len(nb),
      real_redemption_tx=len(rt),real_cdp_redeemed=round(rt.cdp_redeemed.sum(),1),real_flow_net_usd=round(rt.flow_net_usd.sum(),2),
      real_best_tx_margin_pct=round((rt.flow_net_usd/rt.cdp_redeemed*100).max(),2) if len(rt) else None,model_margin_pct_at_best=round(e.profit_net_usd/e.best_x_cdp*100,2),
      ended_by=('redemption tx' if len(rt) else ('CDP bought on pool' if len(buys) else 'oracle/fee/exit move (no CDP pool buy)'))))
t=pd.DataFrame(rows);t.to_csv(D+'top10_check.csv',index=False);pd.set_option('display.width',300);print(t.to_string())
# ---- who reacts
c=ep[ep.captured]
react=c[c.delay_blocks<=1]
sh=lambda col,df:(df[col].value_counts()/len(df)).head(4).round(3).to_dict()
out['reacting_same_or_next_block']=dict(n=int(len(react)),share_of_all_episodes=len(react)/len(ep),share_of_all_profit=float(react.profit_net_usd.sum()/ep.profit_net_usd.sum()),first_eoa_share=sh('first_eoa',react),first_contract_share=sh('first_contract',react))
out['all_captured_first_eoa_share']=sh('first_eoa',c);out['all_captured_first_contract_share']=sh('first_contract',c)
g=c.groupby('first_eoa').profit_net_usd.sum().sort_values(ascending=False);out['captured_profit_by_first_eoa_share']=(g/g.sum()).head(5).round(3).to_dict()
# ---- unclaimed
u=ep[~ep.captured]
out['unclaimed']=dict(n=len(u),usd=float(u.profit_net_usd.sum()),median=float(u.profit_net_usd.median()),share_single_block=float((u.n_prof_blocks==1).mean()),share_lt_0p25usd=float((u.profit_net_usd<0.25).mean()),share_lt_1usd=float((u.profit_net_usd<1).mean()),
  median_best_x=float(u.best_x_cdp.median()),median_gas=float(u.gas_usd.median()),median_gross=float(u.profit_gross_usd.median()),captured_median_usd=float(c.profit_net_usd.median()),top5=u.sort_values('profit_net_usd',ascending=False).head(5)[['start_block','n_prof_blocks','profit_net_usd','best_x_cdp']].round(2).to_dict('records'))
# unclaimed ones where a redemption occurred shortly after window (late reaction)
rb=np.sort(rd.block.values);late=[]
for _,e in u.iterrows():
    i=np.searchsorted(rb,e.end_block+1,'right');late.append(rb[i]-e.end_block if i<len(rb) else np.nan)
u=u.assign(next_redemption_after_end=late);out['unclaimed']['median_blocks_to_next_redemption_after_end']=float(np.nanmedian(late));out['unclaimed']['share_next_redemption_within_30_blocks']=float((u.next_redemption_after_end<=30).mean())
# ---- match totals vs step 2
out['captured_real_flow_net_usd_in_windows']=float(c.captured_net_flow_usd.sum());out['captured_model_usd']=float(c.profit_net_usd.sum())
atom=rd[rd.atomic_label=='atomic'];ts0=S.ts_est.min()
for nm,d in (('atomic',atom),('all',rd)):
    m=((d.ts-ts0)//(30*86400)).astype(int);out['step2_flow_net_by_30d_'+nm]=d.groupby(m).flow_net_usd.sum().round(1).to_dict()
rd['month']=pd.to_datetime(rd.ts,unit='s').dt.strftime('%Y-%m');atom=rd[rd.atomic_label=='atomic']
out['step2_flow_net_by_calendar_month_all']=rd.groupby('month').flow_net_usd.sum().round(1).to_dict();out['step2_flow_net_by_calendar_month_atomic']=atom.groupby('month').flow_net_usd.sum().round(1).to_dict()
out['step2_txs_by_calendar_month']=rd.groupby('month').size().to_dict()
ep['cal']=pd.to_datetime(ep.start_ts,unit='s').dt.strftime('%Y-%m');out['episodes_by_calendar_month']={k:dict(n=int(len(g)),usd=float(g.profit_net_usd.sum())) for k,g in ep.groupby('cal')}
# redemption tx not matched to any episode
rbk=rd.block.values;inwin=np.zeros(len(rd),bool)
for _,e in ep.iterrows(): inwin|=(rbk>=e.start_block)&(rbk<=e.end_block+1)
out['redemption_tx_in_some_episode_window']=float(inwin.mean());out['atomic_tx_not_in_any_window']=int((~inwin & (rd.atomic_label=='atomic').values).sum())
json.dump(out,open(D+'step1_match.json','w'),indent=1,default=float);print(json.dumps(out,indent=1,default=float))
