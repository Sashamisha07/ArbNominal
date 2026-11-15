"""Decode redemption events (90d), fetch receipts/txs/blocks; build redemptions table."""
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from rpc import *
from fetch_logs import TMS, CR, TOK
SYM = ['ysyBOLD', 'scrvUSD', 'sUSDS', 'sfrxUSD', 'tBTC', 'WBTC18']
RED = topic('Redemption(uint256,uint256,uint256,uint256,uint256,uint256)')
BRU = topic('BaseRateUpdated(uint256)')
def load():
    df = pd.read_parquet('/home/user/data/usdaf/raw/logs.parquet'); df['t0'] = df.topics.str.split('|').str[0]; return df
def build():
    df = load()
    r = df[df.t0 == RED].copy()
    W = r.data.map(words)
    for j, k in enumerate(['attempted', 'actual', 'coll', 'collfee', 'price', 'rprice']): r[k] = W.map(lambda x: x[j] / 1e18)
    r['branch'] = r.tag.str[2:].astype(int); r['sym'] = r.branch.map(lambda i: SYM[i])
    br = df[df.t0 == BRU][['tx', 'data']].copy(); br['baseRate_after'] = br.data.map(lambda d: int(d, 16) / 1e18)
    txs = sorted(r.tx.unique())
    with ThreadPoolExecutor(8) as ex:
        recs = list(ex.map(receipt, txs)); tt = list(ex.map(tx, txs))
    flush()
    blocks = sorted(set(int(x['blockNumber'], 16) for x in recs))
    with ThreadPoolExecutor(8) as ex: bl = dict(zip(blocks, ex.map(block, blocks)))
    flush()
    T = []
    for rc, t in zip(recs, tt):
        b = int(rc['blockNumber'], 16); bb = bl[b]
        T.append(dict(tx=rc['transactionHash'], block=b, ts=int(bb['timestamp'], 16), txindex=int(rc['transactionIndex'], 16),
                      frm=rc['from'], to=rc['to'], gasUsed=int(rc['gasUsed'], 16), egp=int(rc['effectiveGasPrice'], 16),
                      baseFee=int(bb['baseFeePerGas'], 16), status=int(rc['status'], 16), selector=t['input'][:10],
                      nlogs=len(rc['logs']), miner=bb['miner'], input_len=len(t['input'])))
    T = pd.DataFrame(T)
    # pivot per-branch
    agg = r.groupby('tx').agg(attempted=('attempted', 'sum'), actual=('actual', 'sum')).reset_index()
    for i, s in enumerate(SYM):
        x = r[r.branch == i].groupby('tx').agg(**{f'{s}_actual': ('actual', 'sum'), f'{s}_coll': ('coll', 'sum'), f'{s}_collfee': ('collfee', 'sum'),
                                               f'{s}_price': ('price', 'first'), f'{s}_rprice': ('rprice', 'first')}).reset_index()
        agg = agg.merge(x, on='tx', how='left')
    agg = agg.merge(br.groupby('tx').baseRate_after.last().reset_index(), on='tx', how='left')
    out = T.merge(agg, on='tx')
    # implied redemption rate from fee/coll
    def rate(row):
        for s in SYM:
            c, f = row.get(f'{s}_coll'), row.get(f'{s}_collfee')
            if pd.notna(c) and c + f > 0: return f / (c + f)
    out['rate'] = out.apply(rate, axis=1)
    out['prio_gwei'] = (out.egp - out.baseFee) / 1e9
    out['gas_eth'] = out.gasUsed * out.egp / 1e18
    out = out.sort_values(['block', 'txindex'])
    out.to_parquet('/home/user/data/usdaf/raw/redemptions_base.parquet')
    return out
if __name__ == '__main__':
    o = build()
    print(len(o), o.status.value_counts().to_dict())
    print(o[['actual', 'rate', 'gasUsed', 'prio_gwei']].describe().to_string())
    print(o.groupby(['frm', 'to', 'selector']).agg(n=('tx', 'size'), vol=('actual', 'sum')).sort_values('n', ascending=False).to_string())
