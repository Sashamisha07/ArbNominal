"""Fetch all raw logs for USDaf period (90d). Cached in data/usdaf/raw/logs.parquet."""
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from rpc import *
START, END = 25769792, 26415389
CR = '0x33d68055cd54061991b2e98b9ab326ffce4d60fe'; TOK = '0x9cf12ccd6020b6888e4d4c4e4c7aca33c1eb91f8'
TMS = ['0xf8a25a2e4c863bb7cea7e4b4eeb3866bb7f11718', '0x7aff0173e3d7c5416d8caa3433871ef07568220d', '0x53ce82ac43660aab1f80fecd1d74afe7a033d505',
       '0x478e7c27193aca052964c3306d193446027630b0', '0xfb17d0402ae557e3efa549812b95e931b2b63bce', '0x7bd47eca45ee18609d3d64ba683ce488ca9320a3']
CURVE = {'curve_4pool': '0x8b878afe454e31cf0a79c6d7cf2f077dd286c12f', 'curve_frxusd': '0x20d4c49a873eaeff76efbd0cf19002f6e19ef52c',
         'curve_scrvusd': '0x3be454c4391690ab4ddae3fb987c8147b8ecc08a'}
PM = '0x000000000004444c5dc75cb358380d2e3de08a90'
V4IDS = {'v4_usdt': '0xcd799508ddaa319e608547d3291a1a512da9a9acdd40599d89019ec82e3cf1e8',
         'v4_bold': '0x6ff8ea0d16092f4cd43c07256f35f07684db50d781ffd26dffd95a0cdb0bdcb7',
         'v4_crvusd': '0x7b2aabdb9feb8ca489df6e4beb0d9678c1436be51bf6a49e001cc7c711fa53fc'}
BALV = '0xba1333333333a1ba1108e8412f11850a5c319ba9'; BALPOOL = '0x38ebe0c5a3e12592a075fc91eb602fe41a491d6b'
V4SWAP = topic('Swap(bytes32,address,int128,int128,uint160,uint128,int24,uint24)')
V4MOD = topic('ModifyLiquidity(bytes32,address,int24,int24,int256,bytes32)')
BALSWAP = topic('Swap(address,address,address,uint256,uint256,uint256,uint256)')
STEP = 100000
def chunks():
    s = START
    while s <= END:
        yield s, min(END, s + STEP - 1); s += STEP
def job(args):
    tag, address, topics = args
    out = []
    for a, b in chunks():
        for l in logs(address, topics, a, b, ns='logs', step=STEP):
            l['tag'] = tag; out.append(l)
    return out
def main():
    jobs = [(f'tm{i}', tm, []) for i, tm in enumerate(TMS)] + [('cr', CR, [])]
    jobs += [(k, v, []) for k, v in CURVE.items()]
    jobs += [(k, PM, [[V4SWAP, V4MOD], v]) for k, v in V4IDS.items()]
    jobs += [('bal', BALV, [BALSWAP, '0x' + w(BALPOOL)])]
    with ThreadPoolExecutor(6) as ex: res = list(ex.map(job, jobs))
    flush()
    rows = [l for r in res for l in r]
    df = pd.DataFrame([{'tag': l['tag'], 'address': l['address'], 'block': int(l['blockNumber'], 16), 'tx': l['transactionHash'],
                        'li': int(l['logIndex'], 16), 'topics': '|'.join(l['topics']), 'data': l['data']} for l in rows])
    df = df.sort_values(['block', 'li']).reset_index(drop=True)
    df.to_parquet('/home/user/data/usdaf/raw/logs.parquet')
    print(df.groupby('tag').size())
if __name__ == '__main__': main()
