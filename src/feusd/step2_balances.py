# Step 2, method (b): balance diffs of bot addresses (S from method a) at block B-1 vs B (ERC20 balanceOf + native HYPE), valued like method (a). Includes gas implicitly via native balance of EOA.
import json
from lib import *
from step2_flows import STAB
def bal(tok,addr_,b):
    r=call(tok,'balanceOf(address)',a(addr_),b); return 0 if isinstance(r,dict) else u(r)
def nat(addr_,b):
    return int(rpc('eth_getBalance',[addr_,hex(b)]),16)
def one(row):
    S=json.loads(row.S); toks=set(json.loads(row.tokens))|set(STAB)|{TOK['WHYPE'],TOK['WSTHYPE'],TOK['FEUSD']}
    b=row.block; usd=0.0; nat_d=0
    d={}
    for ad in S:
        for tk in toks:
            d[tk]=d.get(tk,0)+bal(tk,ad,b)-bal(tk,ad,b-1)
        nat_d+=nat(ad,b)-nat(ad,b-1)
    for tk,v in d.items():
        if tk in STAB: usd+=v/10**STAB[tk]
        elif tk==TOK['FEUSD']: usd+=v/1e18
        elif tk==TOK['WHYPE'] and row.P_whype==row.P_whype: usd+=v/1e18*row.P_whype
        elif tk==TOK['WSTHYPE'] and row.P_wst==row.P_wst: usd+=v/1e18*row.P_wst
    usd+=nat_d/1e18*row.P_whype
    return dict(txhash=row.txhash,pnl_bal_usd=usd,native_delta_hype=nat_d/1e18)
if __name__=='__main__':
    D=pd.read_parquet(f'{OUT}/step2_flows.parquet')
    # wst price fallback for txs without wst branch: irrelevant (no wst flows)
    res=pmap(one,list(D.itertuples()),4)
    pd.DataFrame(res).to_parquet(f'{RAW}/step2_balance_diffs.parquet'); print('done',len(res))
