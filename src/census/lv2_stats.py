from lv2_rpc import *
import sys,json
def a(x): return hex(x)[2:].zfill(64)
def stats(n,cr,tok):
    out={}
    sup=num(call(n,tok,'totalSupply()'))/1e18
    out['supply']=sup
    out['baseRate']=num(call(n,cr,'baseRate()'))/1e18
    out['rateDecay']=num(call(n,cr,'getRedemptionRateWithDecay()'))/1e18
    for pct in (0.001,0.01):
        out['fee_%gpct_supply'%(pct*100)]=num(call(n,cr,'getRedemptionRateForRedeemedAmount(uint256)',a(int(sup*pct*1e18))))/1e18
    tot=num(call(n,cr,'totalCollaterals()'));br=[]
    for i in range(tot):
        tm=addr(call(n,cr,'getTroveManager(uint256)',a(i)))
        r=call(n,tm,'getUnbackedPortionPriceAndRedeemability()')
        d=num(call(n,tm,'getEntireBranchDebt()'))/1e18
        sh=num(call(n,tm,'shutdownTime()'))
        if isinstance(r,str) and len(r)>=194:
            u=int(r[2:66],16)/1e18;p=int(r[66:130],16)/1e18;rd=int(r[130:194],16)
        else: u=p=rd=r
        br.append((i,d,u,p,rd,sh,tm))
    out['branches(idx,debt,unbacked,price,redeemable,shutdownTime)']=br
    return out
if __name__=='__main__':
    n,cr,tok=sys.argv[1:4]
    print(json.dumps(stats(n,cr,tok),indent=0,default=str))
