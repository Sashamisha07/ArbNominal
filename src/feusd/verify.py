# Step 1.6: verify top-10 episodes: (a) independent re-quote at the peak block (exactIn instead of exactOut), (b) neighbouring real swaps (receipts/logs) vs quotes at the block before them, (c) redemption txs after the episode start.
import json, sys
from stage_b import *
from stage_b_run import exact
import episodes
def requote(B,alloc_json,buys_json):
    al=json.loads(alloc_json); buys=json.loads(buys_json); out={}
    X=0.0
    for n,xi in al.items():
        g,Q,tin,ft,dec,pf=ROUTES[n]; spend=buys[n]
        if n=='CURVE_USDe':
            r=call(CURVE,'get_dy(int128,int128,uint256)',w(1)+w(0)+w(int(spend*10**dec)),B); got=None if isinstance(r,dict) else u(r)/1e18
        else:
            got=q_in(Q,tin,TOK['FEUSD'],int(spend*10**dec),ft,B); got=None if got is None else got/1e18
        out[n]=dict(spend=spend,alloc_feusd=xi,exactin_feusd=got)
        X+=got if got else 0
    return out,X
def neighbours(P,B,k0=5,k1=15):
    s=P[(P.block>=B-k0)&(P.block<=B+k1)&(P.pool.isin(['0x44a59f7859f199768e585133e0a5ab2da1350600','0x7d31b4a859d73532741cf19153cafe2c21ef03c4']))&(P.d_feusd<0)].copy()
    res=[]
    for r in s.itertuples():
        first=P[(P.pool==r.pool)&(P.block==r.block)].logindex.min()==r.logindex
        qd=r.d_quote; fe=-r.d_feusd
        row=dict(block=r.block,pool=r.pool[:10],txhash=r.txhash,feusd_out=fe,quote_in=qd,real_px=qd/fe,first_in_block=first)
        if first and qd>0:
            g,Q,tin,ft,dec,pf=ROUTES['PX_USDT0' if r.pool.startswith('0x44a5') else 'HS_USDT0']
            qq=q_in(Q,tin,TOK['FEUSD'],int(round(qd*10**dec)),ft,r.block-1)
            row['quoted_feusd_at_b-1']=None if qq is None else qq/1e18
            row['quote_vs_real_bps']=None if qq is None else (qq/1e18/fe-1)*1e4
        res.append(row)
    return res
if __name__=='__main__':
    E,pr,R=episodes.build()
    top=E.nlargest(10,'peak_profit_usd')
    P=pd.read_parquet(f'{RAW}/pool_prices_from_logs.parquet')
    F=pd.read_parquet(f'{OUT}/step2_flows.parquet')
    out=[]
    for e in top.itertuples():
        B=e.peak_block; r=R.loc[B]
        rq,Xr=requote(B,r['cnt_alloc'],r['cnt_buys'])
        # independent profit with exactIn feUSD actually received
        rate=u(call(CR,'getRedemptionRateForRedeemedAmount(uint256)',w(int(Xr*1e18)),B))/1e18
        nb=neighbours(P,B)
        red=F[(F.block>=e.start_block-2)&(F.block<=(e.next_event_block or e.end_block)+60)][['txhash','block','frm','to','redeemed','atomic','pnl_flow_usd']]
        out.append(dict(episode_id=e.episode_id,peak_block=B,start_block=e.start_block,peak_profit_usd=e.peak_profit_usd,exact_X=r['cnt_X'],exactin=rq,X_exactin=Xr,rate_exact=r['cnt_rate_exact'],rate_at_Xr=rate,rev=r['cnt_rev'],rev_direct=r['cnt_rev_direct'],neighbours=nb,redemptions=red.to_dict('records')))
        print('ep',e.episode_id,B,round(e.peak_profit_usd,2),'X',round(r['cnt_X'],1),'Xr',round(Xr,1),flush=True)
    json.dump(out,open(f'{OUT}/top10_verification.json','w'),indent=1,default=str)
