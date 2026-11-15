"""Step-1 / 4: exact confirmation + size optimisation with historical eth_call at block B (state at END of block B).
Per candidate block (screen margin > CAND_THR):
  * TroveManager.getUnbackedPortionPriceAndRedeemability() x4 -> (unbacked, protocol price, redeemable): branch split of x (CollateralRegistry rule:
    redeemAmount_i = x*unbacked_i/sum(unbacked of redeemable branches); shutdown / TCR<SCR branches excluded; x capped at total unbacked)
  * CollateralRegistry.getRedemptionRateForRedeemedAmount(x) at B (fee incl. decay + baseRate increment from x)
  * collateral_i = amount_i*10^dec/price_i ; net = collateral*(1-rate)
  * buy x CDP on CDP/USDT0 pool: exact-out swap through the real pool code (quoter.py trick), cost in USDT0
  * sell each collateral through the route chosen by the screen (best spot route per hop): real pool swap quotes, chained
  profit = sum(exit USDT0) - buy cost - gas; flash: flash-swap from the CDP/USDT0 pool itself (what the bots do) => no separate flash fee.
Stage A: sizes 50,400 CDP -> keep blocks with profit>est.gas. Stage B: 8 coarse sizes (30..4000) + 4 refinement = 12 (+2 from A = 14 evaluations).
Usage: s15_confirm.py A|B|VAL [seconds]   (resumable parts in raw/confirm_parts)"""
import sys,os,time,glob;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
from common import *
from rpcbatch import *
import quoter
import pandas as pd,numpy as np
D='/home/user/arbnominal/data/enosys/';R=D+'raw/';P=R+'confirm_parts/';os.makedirs(P,exist_ok=True)
CAND_THR=-0.0002;GAS_EST_FLR=3.1
MAIN="0x975f0369d31f1dd79abf057ad369ae7d5b9f6fb4"
TOK={'CDP':CDP.lower(),'FXRP':"0xad552a648c74d49e10027ab8a618a3ad4901c5be",'WFLR':"0x1d80c49bbbcd1c0911346656b529df9e5c2f783d",'sFLR':"0x12e605bc104e93b45e1ad99f9e555f659051c2bb",'stXRP':"0x4c18ff3c89632c3dd62e796c0afa5c07c4c1b2b3",'USDT0':"0xe7cd86e13ac4309349f30b3435a9d337750fc82d"}
DEC={'FXRP':6,'WFLR':18,'sFLR':18,'stXRP':6}
TMS={"FXRP":"0xc46e7d0538494feb82b460b9723daba0508c8fb1","WFLR":"0xb6cb0c5301d4e6e227ba490cee7b92eb954ac06d","stXRP":"0x3866d5ea3c04a1371d8c6f75529064455eb43220","sFLR":"0xb7997ecdce5db9036c54e128d9efbcdcdc7c9303"}
ep=pd.read_csv(D+'exit_pools.csv').set_index('pool');TOK0=ep.token0.to_dict()
W=lambda h,o=0:int(h[2+64*o:66+64*o],16)
def sreq(pool,zfo,amt,blk):
    a=amt if amt>=0 else (1<<256)+amt
    d=quoter.SWAP+pad(quoter.X)+pad("0x%x"%(1 if zfo else 0))+hex(int(a))[2:].rjust(64,"0")+hex(quoter.MINP if zfo else quoter.MAXP)[2:].rjust(64,"0")+hex(0xa0)[2:].rjust(64,"0")+"0"*64
    return {"jsonrpc":"2.0","method":"eth_call","params":[{"from":quoter.X,"to":pool,"data":"0x"+d},hex(int(blk)),{quoter.X:{"code":quoter.XCODE}}]}
def run(reqs,workers=6):
    ch=[reqs[i:i+10] for i in range(0,len(reqs),10)]
    return [x for c in pmap(ch,batch,workers) for x in c]
def swap_out(resp,tout_is0):
    d=quoter.parse(resp)
    if d is None: return None
    return -(d[0] if tout_is0 else d[1])
def tm_data(blocks):
    reqs=[ec(t,"0x"+sel("getUnbackedPortionPriceAndRedeemability()")[2:],b) for b in blocks for t in TMS.values()]
    r=run(reqs);out={}
    for i,b in enumerate(blocks):
        d={}
        for j,k in enumerate(TMS):
            x=r[4*i+j]
            if "result" not in x: d=None;break
            h=x["result"];d[k]=(W(h),W(h,1),bool(W(h,2)))
        out[b]=d
    return out
def plan_of(row):
    pf=row.route_FXRP_USDT0;T=TOK
    if row.route_WFLR_via=='via': w=[(row.route_WFLR_FXRP,'WFLR','FXRP'),(pf,'FXRP','USDT0')]
    else: w=[(row.route_WFLR_USDT0,'WFLR','USDT0')]
    return {'FXRP':[(pf,'FXRP','USDT0')],'WFLR':w,'sFLR':[(row.route_sFLR_WFLR,'sFLR','WFLR')]+w,'stXRP':[(row.route_stXRP_FXRP,'stXRP','FXRP'),(pf,'FXRP','USDT0')]}
def evaluate(items):
    """items: list of dict(block,x(CDP float),plan,tm). returns list of dict rows"""
    n=len(items)
    fee=run([ec(CR,"0x"+sel("getRedemptionRateForRedeemedAmount(uint256)")[2:]+hex(int(it['x']*10**18))[2:].rjust(64,"0"),it['block']) for it in items])
    buy=run([sreq(MAIN,False,-int(it['x']*10**18),it['block']) for it in items])
    res=[]
    for it,f,b in zip(items,fee,buy):
        r=dict(block=it['block'],x=it['x'],ok=True)
        d=quoter.parse(b)
        tm=it['tm']
        if "result" not in f or d is None or tm is None: r['ok']=False;res.append(r);continue
        rate=W(f["result"]);r['rate']=rate/1e18;r['buy_usdt0']=d[1]/1e6
        xr=int(it['x']*10**18);tot=sum(v[0] for v in tm.values() if v[2])
        if tot==0: r['ok']=False;res.append(r);continue
        xr=min(xr,tot);r['x_eff']=xr/1e18
        rem=xr;un=tot;amts={}
        for k in ['FXRP','WFLR','stXRP','sFLR']:   # branch order index 0..3 in CR: FXRP,WFLR,stXRP,sFLR
            u,pr,red=tm[k]
            if red and u>0:
                a=xr_i=min(rem,xr*u//tot) if False else xr*u//tot
                amts[k]=a*10**DEC[k]//pr if a>0 else 0
        for k in ['FXRP','WFLR','stXRP','sFLR']:
            amts.setdefault(k,0);amts[k]=amts[k]-amts[k]*rate//10**18
        r['amts']=amts;res.append(r)
    # exit hops
    cur={}
    for i,r in enumerate(res):
        if r['ok']:
            for k,a in r['amts'].items(): cur[(i,k)]=a
    nh=max(len(items[i]['plan'][k]) for (i,k) in cur) if cur else 0
    for lvl in range(nh):
        keys=[(i,k) for (i,k) in cur if lvl<len(items[i]['plan'][k]) and cur[(i,k)]>0]
        reqs=[];meta=[]
        for (i,k) in keys:
            pool,tin,tout=items[i]['plan'][k][lvl]
            zfo=TOK[tin]==TOK0[pool];reqs.append(sreq(pool,zfo,cur[(i,k)],items[i]['block']));meta.append(((i,k),not zfo))
        rr=run(reqs)
        for (key,t0),x in zip(meta,rr):
            o=swap_out(x,t0)
            if o is None: res[key[0]]['ok']=False;o=0
            cur[key]=o
    for i,r in enumerate(res):
        if r['ok']:
            for k in ['FXRP','WFLR','stXRP','sFLR']: r['out_'+k]=cur[(i,k)]/1e6
            r['exit_usdt0']=sum(r['out_'+k] for k in ['FXRP','WFLR','stXRP','sFLR'])
            r['profit_gross']=r['exit_usdt0']-r['buy_usdt0']
        r.pop('amts',None)
    return res
if __name__=='__main__':
    mode=sys.argv[1];budget=float(sys.argv[2]) if len(sys.argv)>2 else 500;t0=time.time()
    S=pd.read_parquet(R+'screen.parquet');C=S[S.margin>CAND_THR].reset_index(drop=True)
    if mode=='VAL':
        d=pd.read_csv(D+'redemptions.csv');d=d[d.first_in_block&(d.block>0)].sample(120,random_state=1)
        bl=[int(b)-1 for b in d.block];tm=tm_data(bl);rows=[]
        for (_,t),b in zip(d.iterrows(),bl):
            if tm[b] is None: continue
            f=run([ec(CR,"0x"+sel("getRedemptionRateForRedeemedAmount(uint256)")[2:]+hex(int(t.cdp_redeemed*1e18))[2:].rjust(64,"0"),b)])[0]
            rate=W(f["result"])/1e18;xr=int(t.cdp_redeemed*1e18);tot=sum(v[0] for v in tm[b].values() if v[2])
            for k in TMS:
                u,pr,red=tm[b][k];a=xr*u//tot if red else 0
                pred=a*10**DEC[k]//pr/10**DEC[k]*(1-rate) if a else 0
                act=t[k+'_coll_out'];rows.append(dict(tx=t.tx,branch=k,pred=pred,actual=act,cdp_pred=a/1e18,cdp_actual=t[k+'_cdp']))
        v=pd.DataFrame(rows);v['err']=(v.pred/v.actual-1).where(v.actual>0);v['cdp_err']=(v.cdp_pred-v.cdp_actual)
        print(len(v),"branch rows");print(v.err.describe(percentiles=[.5,.9,.99]));print("cdp split abs err max",v.cdp_err.abs().max())
        v.to_csv(D+'validation_branch_model.csv',index=False);sys.exit()
    sizes_A=[50,400];coarse=[30,60,120,250,500,1000,2000,4000]
    parts=range(0,len(C),100)
    for i in parts:
        fa=f"{P}{mode}_{i}.parquet"
        if os.path.exists(fa): continue
        if time.time()-t0>budget: break
        c=C.iloc[i:i+100];tm=tm_data(list(c.block))
        if mode=='A':
            items=[dict(block=int(r.block),x=x,plan=plan_of(r),tm=tm[int(r.block)]) for _,r in c.iterrows() for x in sizes_A]
            out=evaluate(items)
        else:
            A=pd.concat([pd.read_parquet(f) for f in glob.glob(P+'A_*.parquet')])
            pas=set(A[A.pass_A].block);c=c[c.block.isin(pas)]
            if len(c)==0: pd.DataFrame().to_parquet(fa);continue
            items=[dict(block=int(r.block),x=x,plan=plan_of(r),tm=tm[int(r.block)]) for _,r in c.iterrows() for x in coarse]
            out=evaluate(items);o=pd.DataFrame(out);ref=[]
            for b,g in o[o.ok].groupby('block'):
                g=g.sort_values('x');j=g.profit_gross.values.argmax();xs=g.x.values;xb=xs[j]
                lo=xs[j-1] if j>0 else xb/2;hi=xs[j+1] if j<len(xs)-1 else xb*2
                for x in [lo*(xb/lo)**0.5,xb*(hi/xb)**0.5,lo*(xb/lo)**0.75,xb*(hi/xb)**0.25]: ref.append(dict(block=b,x=float(x),plan=plan_of(c[c.block==b].iloc[0]),tm=tm[b]))
            out+=evaluate(ref)
        o=pd.DataFrame(out)
        if mode=='A':
            flr=c.set_index('block').flr.to_dict();o['flr']=o.block.map(flr)
            o['pass_A']=o.get('profit_gross',pd.Series(dtype=float))>GAS_EST_FLR*o.flr
            o['pass_A']=o.groupby('block').pass_A.transform('max')
        o.to_parquet(fa);print(mode,i,len(c),round(time.time()-t0),flush=True)
    print("done",len(glob.glob(P+mode+'_*.parquet')),"of",len(parts))
