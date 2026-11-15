# Stage B: exact economics at candidate blocks using archive eth_call (Quoter V2 exactOut for buys, Curve get_dx, TM oracle state, CR fee) and WHYPE-sale chain quotes.
import sys, json, math, bisect
from lib import *
import numpy as np
NEST='0x728c8e4e89472b96bd2b830438e0cb458f141db9'   # Nest(Algebra) wstHYPE/WHYPE 0.005%: token0=WHYPE token1=wstHYPE
CURVE='0xaa00bf46394774938922e282f6c4b07f5059651f'
GAS_USED=1_670_000      # median gasUsed of observed redemption txs (865 txs, 1.67M)
PRIO=10**8              # priority fee 0.1 gwei (minimum observed effGasPrice) - see write-up
GX=[20,40,80,160,320,640,1280,2560,5120,10240,20480,40960]        # feUSD sizes for buy curves
GS=[0.25,0.5,1,2,4,8,16,32,64,128,256,512,1024]                    # WHYPE sizes for sale curve
ROUTES={ # name: (group, quoter or None, tokenIn, fee_tier, decimals_in, pool fee)
 'PX_USDT0':('A',QPX,TOK['USDT0'],100,6,0.0001),
 'HS_USDT0':('A',QHS,TOK['USDT0'],100,6,0.0001),
 'HS_WHYPE':('W',QHS,TOK['WHYPE'],3000,18,0.003),
 'HS_USDHL':('UB',QHS,TOK['USDHL'],100,6,0.0001),
 'CURVE_USDe':('UB',None,TOK['USDe'],None,18,0.0001)}
def _q(Q,sig,tin,tout,amt,fee,B):
    r=ethcall(Q,SEL(sig)+a(tin)+a(tout)+w(int(amt))+w(fee)+w(0),B)
    if isinstance(r,dict) or r is None: return None
    return u(r,0)
def q_in(Q,tin,tout,amt,fee,B): return _q(Q,'quoteExactInputSingle((address,address,uint256,uint24,uint160))',tin,tout,amt,fee,B)
def q_out(Q,tin,tout,amt,fee,B): return _q(Q,'quoteExactOutputSingle((address,address,uint256,uint24,uint160))',tin,tout,amt,fee,B)
def sale_chain(wh_wei,B):
    """WHYPE -> USDC (PX 0.05%) -> USDT0 (PX 0.01%). returns USDT0 (6dec raw) or None"""
    c=q_in(QPX,TOK['WHYPE'],TOK['USDC'],wh_wei,500,B)
    if c is None: return None
    return q_in(QPX,TOK['USDC'],TOK['USDT0'],c,100,B)
def sale_direct(wh_wei,B): return q_in(QPX,TOK['WHYPE'],TOK['USDT0'],wh_wei,500,B)
def nest_state(B):
    r=call(NEST,'globalState()','',B); sp=u(r,0)/2**96; fee=u(r,2)/1e6
    L=u(call(NEST,'liquidity()','',B)); return sp,fee,L
def wst_to_whype(wst_wei,st):
    """const-L approx of Nest sale of wstHYPE (token1) for WHYPE (token0) """
    sp,fee,L=st; din=wst_wei*(1-fee)
    sp2=sp+din/L
    return L*(1/sp-1/sp2)
def curve_dx(dy,B):
    r=call(CURVE,'get_dx(int128,int128,uint256)',w(1)+w(0)+w(int(dy)),B)
    return None if isinstance(r,dict) else u(r)
def chain_state(B):
    tms={}
    for k in ('WHYPE','wstHYPE','kHYPE','feUBTC'):
        un,pr,red=tm_state(TMS[k],B); tms[k]=dict(unb=un,price=pr,red=red)
    sup=u(call(FEUSD,'totalSupply()','',B))
    return tms,sup
def shares(tms,B):
    tot=sum(v['unb'] for v in tms.values() if v['red'])
    if tot>0: return {k:(v['unb']/tot if v['red'] else 0.0) for k,v in tms.items()}, 'unbacked'
    d={k:(u(call(TMS[k],'getEntireBranchDebt()','',B)) if v['red'] else 0) for k,v in tms.items()}
    t=sum(d.values()); return {k:(d[k]/t if t else 0.0) for k in d}, 'branchdebt'
def build_curves(B,M,names):
    curves={}
    for name in names:
        g,Q,tin,ft,dec,pf=ROUTES[name]
        xs=[0];cs=[0.0];raw=[0]
        for x in GX:
            amt=x*10**18
            c=curve_dx(amt,B) if name=='CURVE_USDe' else q_out(Q,tin,TOK['FEUSD'],amt,ft,B)
            if c is None: break
            xs.append(x);raw.append(c);cs.append(c/10**dec)
        curves[name]=(np.array(xs,float),np.array(cs),np.array(raw,float))
    return curves
def sale_curve(B):
    xs=[0.0];ys=[0.0]
    for g in GS:
        o=sale_chain(int(g*1e18),B)
        if o is None: break
        xs.append(g);ys.append(o/1e6)
    return np.array(xs),np.array(ys)
def optimise(curves,names,salec,sup,rate_dec,sh,Pw,Pst,wh_per_wst,nestfee,Mspot,gas_usd,nest):
    # merge pieces by slope (USD per feUSD)
    pcs=[]
    for n in names:
        xs,cs,raw=curves[n]; g=ROUTES[n][0]
        for i in range(1,len(xs)):
            dx=xs[i]-xs[i-1]; dc=cs[i]-cs[i-1]
            usd=dc*(Mspot if g=='W' else 1.0)
            pcs.append((usd/dx,dx,dc if g!='W' else 0.0,dc if g=='W' else 0.0,n))
    # curves convexity: enforce nondecreasing slope per pool by construction of sort (piece order inside pool kept by stable sort on slope)
    pcs.sort(key=lambda p:p[0])
    X=np.concatenate([[0],np.cumsum([p[1] for p in pcs])]); CU=np.concatenate([[0],np.cumsum([p[2] for p in pcs])]); CW=np.concatenate([[0],np.cumsum([p[3] for p in pcs])])
    if len(X)<2: return None
    sx,sy=salec
    def sale(n):
        if n<=0: return 0.0
        if n>sx[-1]: return -1e18   # outside curve
        return float(np.interp(n,sx,sy))
    best=None
    alloc_fn=lambda x: _alloc(pcs,x)
    for x in np.geomspace(max(X[1]*0.25 if X[1]>0 else 10,5),X[-1],160):
        if x>X[-1]: break
        rate=min(1.0,FLOOR/1e18+rate_dec+x/(sup/1e18))
        cu=float(np.interp(x,X,CU)); cw=float(np.interp(x,X,CW))
        G=(1-rate)*x*(sh['WHYPE']/Pw+sh['wstHYPE']*(wh_per_wst*(1-nestfee))/Pst)
        # approx const-L impact on wst sale ignored here (negligible; included in exact stage)
        net=G-cw
        rev=sale(net)
        prof=rev-cu-gas_usd
        if best is None or prof>best['profit']: best=dict(x=float(x),profit=prof,rate=rate,cost_usd=cu,w_spent=cw,G=G,rev=rev,alloc=alloc_fn(float(x)))
    return best

def _alloc(pcs,x):
    al={};rem=x
    for slope,dx,cu,cw,n in pcs:
        t=min(rem,dx)
        if t<=0: break
        al[n]=al.get(n,0)+t; rem-=t
    return al
