"""Step-1 / 3: screening. For every evaluated block B (state at END of block B) compute the *marginal* (zero-size) redemption-arb margin per 1 CDP
from event-derived spot prices (no per-block RPC):
   margin = (1-rate_B) * sum_i w_i * E_i / p_i  -  px_cdp/(1-0.0005)
  px_cdp : CDP/USDT0 pool price after last Swap <= B     (sqrtPriceX96 from the event)
  rate_B : floor 0.5% + baseRate decayed (BaseRateUpdated/LastFeeOpTimeUpdated events, 0.99807644^minutes)
  w_i    : unbacked-share of branch i (grid every 3000 blocks, TM.getUnbackedPortionPriceAndRedeemability at block)
  E_i    : USDT0 per collateral unit via best exit route, spot*(1-pool fee) from last Swap of each exit pool <= B
  p_i    : protocol price (FTSO grid every 200 blocks, linear interpolation; sFLR/stXRP x exchange rate)
Margin at size 0 is an upper bound of the margin at any size (AMM slippage and fee increment only reduce it), so margin<=0 => no profit at any size.
Pass = margin > -SLACK (SLACK=0.0005 covers oracle interpolation + V2 pools ignored here). Output raw/screen.parquet (all evaluated blocks) + candidates."""
import sys,glob,json;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
import pandas as pd,numpy as np
D='/home/user/arbnominal/data/enosys/';R=D+'raw/'
SLACK=0.0005
sw=pd.read_parquet(R+'cdp_pool_swaps.parquet');ex=pd.read_parquet(R+'exit_pool_swaps.parquet')
ev=pd.read_parquet(R+'redemption_events.parquet');bts=pd.read_parquet(R+'block_ts.parquet').sort_values('block')
gb=pd.concat([pd.read_parquet(f) for f in glob.glob(R+'grid_parts/branch_*.parquet')]).sort_values('block').reset_index(drop=True)
gf=pd.concat([pd.read_parquet(f) for f in glob.glob(R+'grid_parts/ftso_*.parquet')]).sort_values('block').reset_index(drop=True)
be=pd.read_parquet(R+'cr_baserate_events.parquet')
main=sw[sw.pool=='CDP/USDT0'].copy();main['sp']=main.sqrtP.astype(float)/2**96
main['px']=main.sp**2*1e12
main=main.sort_values(['block','logidx']).groupby('block').last()[['px']]
# evaluated blocks: swap blocks of the three CDP pools + redemption blocks (+ optional: exit-pool swap blocks)
EXIT_BLOCKS=len(sys.argv)>1 and sys.argv[1]=='exit'
blocks=set(sw.block)|set(ev.block)
if EXIT_BLOCKS: blocks|=set(ex.block)
B=pd.DataFrame({'block':sorted(blocks)})
B=pd.merge_asof(B,main.reset_index().rename(columns={'px':'px_cdp'}).sort_values('block'),on='block')
B=B.dropna(subset=['px_cdp']).reset_index(drop=True)
ep=pd.read_csv(D+'exit_pools.csv').set_index('pool')
DEC={'FXRP':6,'WFLR':18,'sFLR':18,'stXRP':6,'USDT0':6,'USDC.e':6}
SYM={"0xad552a648c74d49e10027ab8a618a3ad4901c5be":'FXRP',"0x1d80c49bbbcd1c0911346656b529df9e5c2f783d":'WFLR',"0x12e605bc104e93b45e1ad99f9e555f659051c2bb":'sFLR',"0x4c18ff3c89632c3dd62e796c0afa5c07c4c1b2b3":'stXRP',"0xe7cd86e13ac4309349f30b3435a9d337750fc82d":'USDT0',"0xfbda5f676cb37624f28265a144a48b0d6e87d3b6":'USDC.e'}
ex=ex.sort_values(['pool','block','logidx'])
spot={}
for p,g in ex.groupby('pool'):
    g=g.groupby('block').last()
    t0,t1=SYM[ep.loc[p,'token0']],SYM[ep.loc[p,'token1']];fee=ep.loc[p,'fee']
    s=(g.sqrtP.astype(float)/2**96)**2*10.0**(DEC[t0]-DEC[t1])*(1-fee/1e6)
    x=pd.merge_asof(B[['block']],s.rename('v').reset_index(),on='block')
    spot[(t0,t1,p)]=x.v.values
ROUTE={}
def best(t0,t1):
    keys=[(k,v) for k,v in spot.items() if k[0]==t0 and k[1]==t1]
    arr=np.vstack([np.nan_to_num(v,nan=-1) for k,v in keys]);i=arr.argmax(0)
    ROUTE[(t0,t1)]=np.array([k[2] for k,v in keys])[i]
    out=arr.max(0);return np.where(out<0,np.nan,out)
E_FXRP=best('FXRP','USDT0')
wd=best('WFLR','USDT0');wv=best('WFLR','FXRP')*E_FXRP
E_WFLR=np.fmax(wd,wv);ROUTE['WFLR_via']=np.where(np.nan_to_num(wv,nan=-1)>np.nan_to_num(wd,nan=-1),'via','direct')
E_sFLR=best('sFLR','WFLR')*E_WFLR
E_stXRP=best('stXRP','FXRP')*E_FXRP
# oracle
flr=np.interp(B.block,gf.block,gf.flr_usd);xrp=np.interp(B.block,gf.block,gf.xrp_usd)
idx=np.searchsorted(gb.block.values,B.block.values,side='right')-1;idx=np.clip(idx,0,len(gb)-1)
sr=gb.sflr_rate.values[idx];st=gb.stxrp_rate.values[idx]
pF,pW,pS,pT=xrp,flr,flr*sr,xrp*st
un={k:gb[k+'_unbacked'].values[idx]*gb[k+'_redeemable'].values[idx] for k in ['FXRP','WFLR','sFLR','stXRP']}
tot=sum(un.values());w={k:np.where(tot>0,v/np.where(tot>0,tot,1),np.nan) for k,v in un.items()}
# redemption rate
ts=np.interp(B.block,bts.block,bts.ts)
b_=be[be.kind=='base'].groupby('block').last().value.astype(float)/1e18;l_=be[be.kind=='lastop'].groupby('block').last().value.astype(float)
bb=pd.merge_asof(B[['block']],b_.rename('base').reset_index(),on='block').base.fillna(0).values
ll=pd.merge_asof(B[['block']],l_.rename('lop').reset_index(),on='block').lop.values
mins=np.floor(np.maximum(ts-np.nan_to_num(ll,nan=ts[0]),0)/60)
rate=0.005+bb*0.998076443575628800**mins
val=w['FXRP']*E_FXRP/pF+w['WFLR']*E_WFLR/pW+w['sFLR']*E_sFLR/pS+w['stXRP']*E_stXRP/pT
B['rate']=rate;B['val_per_cdp']=val;B['cost_per_cdp']=B.px_cdp/(1-0.0005)
B['margin']=(1-rate)*val-B.cost_per_cdp
for k in w: B['w_'+k]=w[k]
for k,v in dict(FXRP=E_FXRP,WFLR=E_WFLR,sFLR=E_sFLR,stXRP=E_stXRP).items(): B['E_'+k]=v
for k,v in ROUTE.items(): B['route_'+('_'.join(k) if isinstance(k,tuple) else k)]=v
B['flr']=flr;B['xrp']=xrp;B['ts_est']=ts
B['is_redemption_block']=B.block.isin(set(ev.block));B['is_cdp_swap_block']=B.block.isin(set(sw.block))
B['cand']=B.margin>-SLACK
B.to_parquet(R+('screen_exit.parquet' if EXIT_BLOCKS else 'screen.parquet'))
print(len(B),"blocks; margin quantiles",B.margin.quantile([.01,.05,.25,.5,.75,.95,.99]).round(5).to_dict())
for s in (0,-0.0002,-0.0005,-0.001): print("margin >",s,(B.margin>s).sum())
print("cand",B.cand.sum(),"redemption blocks among cand",B[B.cand].is_redemption_block.sum(),"of",B.is_redemption_block.sum())
print(B[['rate','px_cdp','val_per_cdp']].describe().round(5))
