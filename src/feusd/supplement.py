# Supplement to stage A: time-sampled scan (every STEP blocks) to catch profit driven by market-vs-oracle WHYPE price gaps (no feUSD-pool event needed).
# cheap screen: TM WHYPE oracle price + 1-WHYPE sale quote (chain) + ffilled pool prices + local baseRate -> m0; passing samples get the full stage-B evaluation.
import sys
from stage_b_run import *
STEP=int(sys.argv[1]) if len(sys.argv)>1 else 600
if __name__=='__main__':
    L=load_logs(); cand,Wp,Wn=candidates(L); BR=BaseRate(L)
    from fetch_logs import START,END
    samp=list(range(START+STEP,END,STEP))
    Hc=pd.read_parquet(f'{RAW}/block_headers.parquet').sort_values('block')
    tsi=lambda b: float(np.interp(b,Hc.block,Hc.ts))
    idx=sorted(set(Wp.index)|set(samp)); Wp2=Wp.reindex(idx).ffill(); Wn2=Wn.reindex(idx).ffill()
    fn=f'{RAW}/supp_screen_{STEP}.parquet'
    if not os.path.exists(fn):
        def scr(b):
            un,pr,red=tm_state(TMS['WHYPE'],b); s1=sale_chain(10**18,b)
            return dict(block=b,P_whype=pr/1e18,M_net=(s1 or 0)/1e6)
        S=pd.DataFrame(pmap(scr,samp,8)); S.to_parquet(fn)
    S=pd.read_parquet(fn)
    # screen: assume all collateral WHYPE (wst share <=12.6%, its ratio ~ oracle); rate at floor+decayed base
    def m0(r):
        rate=FLOOR/1e18+BR.decayed(r.block,int(tsi(r.block)))/1e18; g=(1-rate)/r.P_whype
        a=max(g*r.M_net/Wp2.loc[r.block,LBL[n]]-1 for n in ('PX_USDT0','HS_USDT0'))
        wv=g/(Wn2.loc[r.block,LBL['HS_WHYPE']]/(1-0.003))-1
        return max(a,wv)
    S['m0']=S.apply(m0,axis=1); S.to_parquet(fn)
    pas=S[S.m0>-0.0003].block.tolist()
    print(len(S),'samples',len(pas),'pass screen',flush=True)
    fo=f'{RAW}/supp_results_{STEP}.parquet'
    H=cached_blocks(pas)
    res=pmap(lambda b:run_block(b,H,BR,Wp2,Wn2),pas,8)
    pd.DataFrame(res).to_parquet(fo); print('DONE')
