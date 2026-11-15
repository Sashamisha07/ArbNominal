import sys, time, json
from stage_b import *
import stage_a
SLACK=0.0015
LBL={'PX_USDT0':'PX feUSD/USDT0 0.01%','HS_USDT0':'HS feUSD/USDT0 0.01%','HS_WHYPE':'HS feUSD/WHYPE 0.3%','HS_USDHL':'HS feUSD/USDHL 0.01%','CURVE_USDe':'Curve feUSD/USDe'}
def candidates(L):
    A=pd.read_parquet(f'{RAW}/stage_a_all.parquet')
    crb=L[L.address==CR].block.unique()
    blocks=sorted(set(A.block)|set(crb))
    Wm=A.pivot_table(index='block',columns='label',values='m_max',aggfunc='last').reindex(blocks).ffill()
    Wp=A.pivot_table(index='block',columns='label',values='px_eff',aggfunc='last').reindex(blocks).ffill()
    Wn=A.pivot_table(index='block',columns='label',values='px_native',aggfunc='last').reindex(blocks).ffill()
    mx=Wm.max(axis=1)
    cand=[b for b in blocks if mx[b]>-SLACK]
    return cand,Wp,Wn
def exact(B,al,tms,sh,st,Pw,Pst,gas_usd):
    X=sum(al.values()); cost_usd=0.0; wsp=0.0; buys={}
    for n,xi in al.items():
        g,Q,tin,ft,dec,pf=ROUTES[n]; amt=int(round(xi))*10**18 if False else int(xi*1e18)
        c=curve_dx(amt,B) if n=='CURVE_USDe' else q_out(Q,tin,TOK['FEUSD'],amt,ft,B)
        if c is None: return None
        buys[n]=c/10**dec
        if g=='W': wsp+=c/1e18
        else: cost_usd+=c/10**dec
    Xw=int(X*1e18)
    rate=u(call(CR,'getRedemptionRateForRedeemedAmount(uint256)',w(Xw),B))/1e18
    unb={k:v['unb'] for k,v in tms.items() if v['red']}; tot=sum(unb.values())
    G=0.0
    for k in ('WHYPE','wstHYPE'):
        if k in unb and tot>0:
            amt=Xw*unb[k]//tot; lot=amt*10**18//tms[k]['price']; coll=lot-lot*int(rate*1e18)//10**18
            G+= coll/1e18 if k=='WHYPE' else wst_to_whype(coll,st)/1e0/1e0 if False else (coll/1e18 if k=='WHYPE' else wst_to_whype(coll,st)/1e18)
    other_share=sum(v for k,v in unb.items() if k not in('WHYPE','wstHYPE'))/tot if tot>0 else 0
    net=G-wsp
    if net<=0: return dict(profit_exact=-1e9)
    s=sale_chain(int(net*1e18),B); sd=sale_direct(int(net*1e18),B)
    if s is None: return None
    rev=s/1e6
    return dict(X=X,rate_exact=rate,cost_usd=cost_usd,w_spent=wsp,G=G,net_whype=net,rev=rev,rev_direct=(sd or 0)/1e6,profit_exact=rev-cost_usd-gas_usd,other_share=other_share,buys=json.dumps(buys),alloc=json.dumps(al))
def run_block(B,H,BR,Wp,Wn):
    row=dict(block=B)
    try:
        ts=int(H.loc[B,'ts']); bf=int(H.loc[B,'basefee']); rate_dec=BR.decayed(B,ts)/1e18
        row.update(ts=ts,basefee=bf,rate_dec=rate_dec)
        tms,sup=chain_state(B); sh,shm=shares(tms,B)
        Pw=tms['WHYPE']['price']/1e18; Pst=tms['wstHYPE']['price']/1e18
        stn=nest_state(B); sp,nfee,Ln=stn; wpw=1/(sp**2)
        s1=sale_chain(10**18,B)
        if s1 is None: row['err']='sale1'; return row
        M=s1/1e6
        gas_usd=GAS_USED*(bf+PRIO)/1e18*Pw
        rate0=FLOOR/1e18+rate_dec
        gper=(1-rate0)*(sh['WHYPE']/Pw+sh['wstHYPE']*(wpw*(1-nfee))/Pst)
        row.update(P_whype=Pw,P_wst=Pst,supply=sup/1e18,share_whype=sh['WHYPE'],share_wst=sh['wstHYPE'],share_other=sh['kHYPE']+sh['feUBTC'],shmode=shm,unb_whype=tms['WHYPE']['unb']/1e18,unb_wst=tms['wstHYPE']['unb']/1e18,M_net=M,gper=gper,gas_usd=gas_usd,rate0=rate0)
        m0={}
        for n in ROUTES:
            lab=LBL[n]; g=ROUTES[n][0]
            if g=='W': m0[n]=gper/(Wn.loc[B,lab]/(1-ROUTES[n][5]))-1
            else: m0[n]=gper*M/Wp.loc[B,lab]-1
        row['m0_json']=json.dumps({k:round(v,6) for k,v in m0.items()})
        row['m0_cnt']=max(m0['PX_USDT0'],m0['HS_USDT0'],m0['HS_WHYPE']); row['m0_all']=max(m0.values())
        if row['m0_all']<=-0.0001: row['stage']='screened'; return row
        names=[n for n in ROUTES if m0[n]>-0.001]
        curves=build_curves(B,M,names); salec=sale_curve(B)
        for tag,grp in (('cnt',('A','W')),('all',('A','W','UB'))):
            nm=[n for n in names if ROUTES[n][0] in grp]
            if not nm: continue
            best=optimise(curves,nm,salec,sup,rate_dec,sh,Pw,Pst,wpw,nfee,M,gas_usd,stn)
            if best is None: continue
            row[f'{tag}_x']=best['x'];row[f'{tag}_profit_interp']=best['profit']
            if best['profit']>-0.5:
                ex=exact(B,{k:v for k,v in best['alloc'].items()},tms,sh,stn,Pw,Pst,gas_usd)
                if ex:
                    for k,v in ex.items(): row[f'{tag}_{k}']=v
        row['stage']='full'
    except Exception as e:
        row['err']=repr(e)[:200]
    return row
if __name__=='__main__':
    L=load_logs(); cand,Wp,Wn=candidates(L)
    lim=int(sys.argv[1]) if len(sys.argv)>1 else None
    if lim: cand=cand[:lim]
    BR=BaseRate(L); H=cached_blocks(cand)
    fn=f'{RAW}/stage_b_results.parquet'
    done=pd.read_parquet(fn) if os.path.exists(fn) else pd.DataFrame()
    todo=[b for b in cand if b not in set(done.block if len(done) else [])]
    print(len(cand),'candidates',len(todo),'todo',flush=True)
    t0=time.time(); res=[]
    CH=200
    for i in range(0,len(todo),CH):
        chunk=todo[i:i+CH]
        rr=pmap(lambda b:run_block(b,H,BR,Wp,Wn),chunk,8)
        done=pd.concat([done,pd.DataFrame(rr)],ignore_index=True); done.to_parquet(fn)
        print(i+len(chunk),'/',len(todo),round(time.time()-t0),'s',flush=True)
    print('DONE')
