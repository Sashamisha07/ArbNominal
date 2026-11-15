import pandas as pd,numpy as np,json
R='/home/user/arbnominal/data/enosys/raw/';O='/home/user/arbnominal/data/enosys/'
ev=pd.read_parquet(R+'redemption_events.parquet');rc=pd.read_parquet(R+'receipts.parquet');lg=pd.read_parquet(R+'receipt_logs.parquet')
px=pd.read_parquet(R+'prices_by_block.parquet').set_index('block');bts=pd.read_parquet(R+'block_ts.parquet').set_index('block')
fl=pd.read_parquet(R+'flows.parquet');bal=pd.read_parquet(R+'balances.parquet')
TOK={"0x6cd3a5ba46fa254d4d2e3c2b37350ae337e94a0f":("CDP",18),"0xad552a648c74d49e10027ab8a618a3ad4901c5be":("FXRP",6),"0x1d80c49bbbcd1c0911346656b529df9e5c2f783d":("WFLR",18),"0x12e605bc104e93b45e1ad99f9e555f659051c2bb":("sFLR",18),"0x4c18ff3c89632c3dd62e796c0afa5c07c4c1b2b3":("stXRP",6),"0xe7cd86e13ac4309349f30b3435a9d337750fc82d":("USDT0",6),"0xfbda5f676cb37624f28265a144a48b0d6e87d3b6":("USDC.e",6),"NATIVE":("FLR",18)}
def price(sym,b):
    p=px.loc[b]
    return {"CDP":1.0,"USDT0":1.0,"USDC.e":1.0,"FXRP":p.xrp_usd,"stXRP":p.xrp_usd*p.stxrp_rate,"WFLR":p.flr_usd,"sFLR":p.flr_usd*p.sflr_rate,"FLR":p.flr_usd}[sym]
# ---- per-event / per-tx redemption data
for c in ["attempted","actual","coll_sent","coll_fee","price","redemption_price"]: ev[c]=ev[c].astype(object).map(int)
DEC={"FXRP":6,"stXRP":6,"WFLR":18,"sFLR":18}
ev['dec']=ev.branch.map(DEC)
ev['cdp']=ev.actual/1e18
ev['coll_out']=ev.coll_sent/10.0**ev.dec; ev['coll_fee_tok']=ev.coll_fee/10.0**ev.dec
ev['p_evt']=ev.price/1e18
ev['coll_usd']=ev.coll_out*ev.p_evt; ev['fee_usd']=ev.coll_fee_tok*ev.p_evt
ev.drop(columns=['attempted','actual','coll_sent','coll_fee','price','redemption_price']).assign(tm=ev.tm).to_csv(R+'redemption_events_decoded.csv',index=False)
g=ev.groupby('tx')
t=g.agg(block=('block','min'),cdp_redeemed=('cdp','sum'),coll_usd=('coll_usd','sum'),fee_usd=('fee_usd','sum'),n_branch_events=('branch','count')).reset_index()
for b in DEC:
    s=ev[ev.branch==b].groupby('tx')
    t=t.merge(s.coll_out.sum().rename(f'{b}_coll_out'),on='tx',how='left').merge(s.coll_fee_tok.sum().rename(f'{b}_coll_fee'),on='tx',how='left').merge(s.cdp.sum().rename(f'{b}_cdp'),on='tx',how='left')
t=t.fillna(0)
# ---- receipts, gas
t=t.merge(rc.rename(columns={'block':'rblock'}),on='tx')
assert (t.block==t.rblock).all()
t['gas_flr']=t.gas_used.astype(float)*t.eff_gas_price.astype(float)/1e18
t['flr_usd']=t.block.map(px.flr_usd);t['gas_usd']=t.gas_flr*t.flr_usd
t['ts']=t.block.map(bts.ts);t['ntx_in_block']=t.block.map(bts.ntx)
t['first_in_block']=t.txindex==0
# ---- atomic
SW=lg[lg.topic0.isin(["0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67","0xd78ad95f","0x19b47279"]) | lg.topic0.str.startswith("0xd78ad95f") | lg.topic0.str.startswith("0x19b47279")]
sc=SW.groupby('tx').size();t['n_swaps']=t.tx.map(sc).fillna(0).astype(int)
t['atomic']=t.n_swaps>0
# ---- flow method
fl['sym']=fl.token.map(lambda x:TOK.get(x,("?",0))[0]);fl['dec']=fl.token.map(lambda x:TOK.get(x,("?",0))[1])
fl['blk']=fl.tx.map(dict(zip(t.tx,t.block)))
def val(r):
    return 0.0 if r.sym=="?" else r.d/10.0**r.dec*price(r.sym,r.blk)
fl['usd']=fl.apply(val,axis=1)
unp=fl[(fl.sym=="?")&(fl.d!=0)];print("unpriced nonzero net flows:",len(unp),"txs",unp.tx.nunique())
t['flow_gross_usd']=t.tx.map(fl.groupby('tx').usd.sum()).fillna(0.0)
t['unpriced_flow_txs']=t.tx.isin(unp.tx)
t['flow_net_usd']=t.flow_gross_usd-t.gas_usd
for s in ["CDP","FXRP","stXRP","WFLR","sFLR","USDT0","USDC.e"]:
    t[f'flow_{s}']=t.tx.map(fl[fl.sym==s].groupby('tx').usd.sum()).fillna(0.0)
# ---- balance method
bal['block']=bal.block.astype(int);bal['bal']=bal.bal.map(int);bal['sym']=bal.token.map(lambda x:TOK[x][0]);bal['dec']=bal.token.map(lambda x:TOK[x][1])
B=bal.set_index(['acct','token','block']).bal
pairs=bal[['acct','token','block']].drop_duplicates()
pairs=pairs[pairs.block.isin(t.block)]  # block N rows (N-1 rows have N-1 key; handled via lookup)
d_rows=[]
for tx_,blk,idx,a in zip(t.tx,t.block,t.txindex,zip(t.frm.str.lower(),t.to.str.lower())):
    for acct in set(a): d_rows.append((blk,acct,tx_,idx))
da=pd.DataFrame(d_rows,columns=['block','acct','tx','txindex'])
prim=da.sort_values('txindex').groupby(['block','acct']).tx.first().rename('primary_tx').reset_index()
cnt=da.groupby(['block','acct']).tx.nunique().rename('ntx_ours').reset_index()
ba=bal[bal.block.isin(t.block)].copy()
ba=ba.merge(prim,on=['block','acct']);
def bd(r):
    k=(r.acct,r.token,r.block-1)
    return (r.bal-B[k])/10.0**r.dec*price(r.sym,r.block) if k in B.index else np.nan
ba['usd']=ba.apply(bd,axis=1)
print("balance rows missing prev:",ba.usd.isna().sum())
ba_acct=ba.groupby(['block','acct','primary_tx']).usd.sum().reset_index()
t['bal_gross_incl_gas_usd']=t.tx.map(ba_acct.groupby('primary_tx').usd.sum())
t['bal_shared_block']=~t.tx.isin(prim.primary_tx)  # not primary for any acct -> its delta is booked on another tx in the block
t['bal_pnl_net_usd']=t.bal_gross_incl_gas_usd   # native deltas of the EOA already include gas
t['bal_pnl_gross_usd']=t.bal_pnl_net_usd+t.gas_usd
t['bal_ok']=t.bal_pnl_net_usd.notna()
# per-account same-block multiplicity flag
tmp=da.merge(cnt,on=['block','acct']);multi=tmp[tmp.ntx_ours>1].tx.unique();t['bal_multi_tx_block']=t.tx.isin(multi)
t['atomic_label']=np.where(t.atomic,'atomic','plain_holder')
t.to_parquet(R+'tx_analysis.parquet')
cols=['tx','block','ts','txindex','first_in_block','ntx_in_block','frm','to','atomic_label','n_swaps','cdp_redeemed','coll_usd','fee_usd']+[f'{b}_{k}' for b in DEC for k in('cdp','coll_out','coll_fee')]+['gas_used','eff_gas_price','gas_flr','flr_usd','gas_usd','flow_gross_usd','flow_net_usd','unpriced_flow_txs','bal_gross_incl_gas_usd','bal_pnl_net_usd','bal_pnl_gross_usd','bal_shared_block','bal_multi_tx_block']+[f'flow_{s}' for s in ["CDP","FXRP","stXRP","WFLR","sFLR","USDT0","USDC.e"]]
t[cols].rename(columns={'frm':'eoa','to':'contract'}).sort_values('block').to_csv(O+'redemptions.csv',index=False)
print(t[['cdp_redeemed','coll_usd','fee_usd','gas_usd','flow_gross_usd','flow_net_usd','bal_pnl_net_usd','bal_pnl_gross_usd']].sum())
print(t.atomic_label.value_counts())
