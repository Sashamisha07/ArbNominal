from common import *
d=pd.read_parquet(RAW+'/state_calls.parquet');toks=sorted(set(d[d.kind=='erc20'].token))
def run():
    reqs=[]
    for t in toks:
        reqs+= [("eth_call",[{"to":t,"data":sel('decimals()')},'latest']),("eth_call",[{"to":t,"data":sel('symbol()')},'latest'])]
    res=batch(reqs,chunk=20);rows=[]
    for i,t in enumerate(toks):
        dec=res[2*i];s=res[2*i+1]
        try: sym=bytes.fromhex(s[2:]); sym=sym[64:64+int.from_bytes(sym[32:64],'big')].decode() if len(sym)>64 else sym.rstrip(b'\0').decode()
        except Exception: sym='?'
        rows.append({"token":t,"decimals":int(dec,16) if dec and dec!='0x' else None,"symbol":sym})
    return pd.DataFrame(rows)
x=cached('tokens',run);print(x.to_string())
