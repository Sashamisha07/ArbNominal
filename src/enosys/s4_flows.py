"""Token-flow table: net ERC20 Transfer deltas (raw units) for account set {tx.from, tx.to} per tx.
Internal moves between from/to cancel."""
import pandas as pd,numpy as np
R='/home/user/arbnominal/data/enosys/raw/'
r=pd.read_parquet(R+'receipts.parquet');l=pd.read_parquet(R+'receipt_logs.parquet')
TR="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
DEP="0xe1fffcc4923d04b559f4d29a8bfc6cda04eb5b0d3c460751c2402c5c5cc9109c"
WD="0x7fcf532c15f0a6db0bd6d0e038bea71d30d808c7d98cb3bf7268a95bf5081b65"
WFLR="0x1d80c49bbbcd1c0911346656b529df9e5c2f783d"
r['acc']=r.apply(lambda x:{x.frm.lower(),(x.to or '').lower()},axis=1)
acc=dict(zip(r.tx,r.acc))
t=l[(l.topic0==TR)&l.topic3.isna()&l.topic2.notna()].copy()
t['src']='0x'+t.topic1.str[-40:];t['dst']='0x'+t.topic2.str[-40:]
t['amt']=t.data.apply(lambda h:int(h[:66],16))
t['acc']=t.tx.map(acc)
t['sgn']=t.apply(lambda x:(1 if x.dst in x.acc else 0)-(1 if x.src in x.acc else 0),axis=1)
t=t[t.sgn!=0]
t['d']=t.sgn*t.amt
f=t.groupby(['tx','address']).d.sum().reset_index().rename(columns={'address':'token'})
# note: native FLR wrap/unwrap leaves no Deposit/Withdrawal event on WNat here; native flows are covered only by the balance method
f['d']=f.d.astype(float)  # raw units; fine for USD valuation
f.to_parquet(R+'flows.parquet')
print(len(f),f.token.nunique());print(f.groupby('token').d.agg(['count','sum']).sort_values('count',ascending=False).head(15))
