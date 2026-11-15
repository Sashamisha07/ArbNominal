"""Step 2: PnL of every redemption tx, two methods. (a) Transfer flows of {EOA, bot contract} minus gas minus coinbase ETH (trace_transaction on drpc);
(b) balance diff B-1 -> B of {EOA, contract} for all tokens touched + ETH (already net of gas/coinbase paid from these addresses)."""
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
from rpc import *
from quotes import *
from redemptions import CR, TOK
TR = topic('Transfer(address,address,uint256)')
ORACLE = {'0x23346b04a7f55b8760e5860aa5a77383d63491cd': '0xc1ed3729cfcf9f93a7dbe1e4669bc67793182d03',  # ysyBOLD
          '0x0655977feb2f289a4ab78af67bab0d17aab84367': '0x5a0605efb3a50adc9f81dd456812953655aa4ec9',  # scrvUSD
          '0xa3931d71877c0e7a3148cb7eb4463524fec27fbd': '0x9d09d5175783f0caa56d6d1e7590c2b935082d10',  # sUSDS
          '0xcf62f905562626cfcdd2261162a51fd02fc9c5b6': '0x48ba7b711a8d5dadc6690de2e86533f70ee5b433',  # sfrxUSD
          '0x18084fba666a33d37592fa2633fd49a74dd93a88': '0x8350b7de6a6a2c1368e7d4bd968190e13e354297',  # tBTC CL
          '0xdc035d45d973e3ec169d2276ddab16f1e407384f': '0xff30586cd0f29ed462364c7e81375fc0c71219b1',  # USDS CL
          '0xf939e0a03fb07f59a73314e73794be0e57ac1b4e': '0xeef0c605546958c1f899b6fb336c20671f9cd49f',  # crvUSD CL
          '0xcacd6fd266af91b8aed52accc382b4e165586e29': '0x9b4a96210bc8d9d55b1908b465d8b0de68b7ff83',  # frxUSD CL
          '0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2': '0x5f4ec3df9cbd43714fe2740f5e3616155c5b8419',  # WETH: ETH/USD CL
          '0x2260fac5e5542a773aa44fbcfedf7c193bc2c599': '0xf4030086522a5beea4988f8ca5b36dbc97bee88c',  # WBTC: BTC/USD CL
          '0xe065bc161b90c9c4bba2de7f1e194b70a3267c47': '0xf4030086522a5beea4988f8ca5b36dbc97bee88c'}  # WBTC18
ONE = {'0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48', '0xdac17f958d2ee523a2206206994597c13d831ec7'}
_dec = {}
def dec(t):
    if t not in _dec: _dec[t] = u(call(t, 'decimals()')) or 18
    return _dec[t]
def price(t, B, cache):
    k = (t, B)
    if k in cache: return cache[k]
    p = None
    if t in ONE: p = 1.0
    elif t in ORACLE:
        r = call(ORACLE[t], 'latestRoundData()', block=B); p = words(r)[1] / 1e8 if r and len(r) > 66 else None
    elif t == BOLD: p = (dy(C_BOLD_USDC, 0, 1, 100, 18, 6, B) or 0) / 100 or None
    elif t == YBOLD: p = (rate4626(YBOLD, B) or 0) * price(BOLD, B, cache)
    elif t == TOK:
        o = buy_venues(B, 100); o = max(v for v in o.values() if v); p = 100 / o   # ask price on best venue
    cache[k] = p; return p
def analyse(row):
    h = row['tx']; B = int(row['block']); rc = receipt(h); frm = rc['from'].lower(); to = (rc['to'] or '').lower()
    me = {frm} if to == CR else {frm, to}
    cache = {}
    flows = {}; touched = set(); usdaf_in_from_other = 0.0
    for l in rc['logs']:
        if not l['topics'] or l['topics'][0] != TR or len(l['topics']) != 3: continue
        t = l['address'].lower(); a, b = addr(l['topics'][1]), addr(l['topics'][2]); v = int(l['data'], 16) if l['data'] != '0x' else 0
        if a in me and b in me: continue
        if a in me or b in me:
            touched.add(t); amt = v / 10**dec(t)
            flows[t] = flows.get(t, 0) + (amt if b in me else -amt)
            if t == TOK and b in me and a != '0x' + '0' * 40: usdaf_in_from_other += amt
    # coinbase payments via trace
    miner = block(B)['miner'].lower(); cb = 0.0; trace_ok = True
    try:
        tr = rpc('trace_transaction', [h], ns='traces', rpcs=['https://eth.drpc.org'])['result']
        for a in tr:
            ac = a.get('action', {})
            if ac.get('to', '').lower() == miner and int(ac.get('value', '0x0'), 16) > 0 and ac.get('from', '').lower() in me | {to}:
                cb += int(ac['value'], 16) / 1e18
    except Exception: trace_ok = False
    eth = eth_usd(B)
    vals = {}; unknown = []
    for t, a in flows.items():
        p = price(t, B, cache)
        if p is None: unknown.append(t); continue
        vals[t] = a * p
    gas_eth = int(rc['gasUsed'], 16) * int(rc['effectiveGasPrice'], 16) / 1e18
    pnl_a = sum(vals.values()) - gas_eth * eth - cb * eth
    # (b) balances
    bal = 0.0; unk_b = []
    for who in me:
        for t in touched:
            b0 = u(call(t, 'balanceOf(address)', [who], block=B - 1)); b1 = u(call(t, 'balanceOf(address)', [who], block=B))
            if b0 is None or b1 is None: unk_b.append(t); continue
            p = price(t, B, cache)
            if p is None: unk_b.append(t); continue
            bal += (b1 - b0) / 10**dec(t) * p
        e0 = int(rpc('eth_getBalance', [who, hex(B - 1)], ns='bal')['result'], 16); e1 = int(rpc('eth_getBalance', [who, hex(B)], ns='bal')['result'], 16)
        bal += (e1 - e0) / 1e18 * eth
    return dict(tx=h, me='|'.join(sorted(me)), atomic=usdaf_in_from_other > 0, usdaf_bought=usdaf_in_from_other, pnl_flows=pnl_a, pnl_balance=bal,
                gas_usd=gas_eth * eth, coinbase_eth=cb if trace_ok else np.nan, coinbase_usd=cb * eth if trace_ok else np.nan, trace_ok=trace_ok,
                gross_flows=sum(vals.values()), unknown_tokens='|'.join(unknown + unk_b), eth_usd=eth)
def main():
    r = pd.read_parquet('/home/user/data/usdaf/raw/redemptions_base.parquet')
    with ThreadPoolExecutor(6) as ex: res = list(ex.map(analyse, r.to_dict('records')))
    flush()
    P = pd.DataFrame(res); out = r.merge(P, on='tx')
    # same-block multiple txs from same bot -> balance method ambiguous
    out['same_block_dup'] = out.duplicated(['block', 'me'], keep=False)
    out.to_parquet('/home/user/data/usdaf/raw/redemptions_pnl.parquet')
    print(out[['pnl_flows', 'pnl_balance', 'gas_usd', 'coinbase_usd']].describe().to_string())
if __name__ == '__main__': main()
