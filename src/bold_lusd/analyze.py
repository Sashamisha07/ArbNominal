from common import *
import glob,collections
BOLD='0x6440f144b7e50d6a8439336510312d2f54beb01d';LUSD='0x5f98805a4e8be255a32880fdec7f6728c6568ba0'
INFRA={'0x000000000004444c5dc75cb358380d2e3de08a90','0xba12222222228d8ba445958a75a0704d566bf2c8','0xba1333333333a1ba1108e8412f11850a5c319ba9','0xbbbbbbbbbb9cc5e90e3b3af64bdaf62c37eeffcb','0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2'}
PROTO={'0xf949982b91c8c61e952b3ba942cbbfaef5386684','0x7bcb64b2c9206a5b699ed43363f6f98d4776cf5a','0xa2895d6a3bf110561dfe4b71ca539d84e1928b22','0xb2b2abeb5c357a234363ff5d180912d319e3e19e','0xa39739ef8b0231dbfa0dcda07d7e29faabcf4bb2'}
BR_COLL={0:'weth',1:'wsteth',2:'reth'}
TR=topic('Transfer(address,address,uint256)');WDEP=topic('Deposit(address,uint256)');WWD=topic('Withdrawal(address,uint256)');WETHA='0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2'
SWAPS={topic(s):n for s,n in [('Swap(address,address,int256,int256,uint160,uint128,int24)','univ3'),('Swap(address,uint256,uint256,uint256,uint256,address)','univ2'),
 ('Swap(bytes32,address,int128,int128,uint160,uint128,int24,uint24)','univ4'),('TokenExchange(address,int128,uint256,int128,uint256)','curve'),
 ('TokenExchange(address,int128,uint256,int128,uint256,uint256,uint256)','curve_ng'),('TokenExchangeUnderlying(address,int128,uint256,int128,uint256)','curve_und'),
 ('Swap(address,address,int256,int256,uint160,uint128,int24,uint24,uint24)','univ3_pancake'),('Swap(address,address,address,uint256,uint256,uint256,uint256)','balv3'),
 ('Swap(bytes32,address,address,uint256,uint256)','balv2')]}
SWAPS['0x2170c741c41531aec20e7c107c24eecfdd15e69c9bb0a8dd37b1840b9e0b207b']='balv2'
STABLE=set('USDC USDT DAI USDS USDe BOLD LUSD crvUSD FRAX GHO USDaf frxUSD DOLA scrvUSD'.split())
tok=pd.read_parquet(RAW+'/tokens.parquet').set_index('token')
st=pd.concat([pd.read_parquet(RAW+'/state_calls.parquet'),pd.read_parquet(RAW+'/state_calls2.parquet')])
P={};Bal={}
for k,g in st.groupby('kind'):
    if k in('cl_eth','wst_per','reth_rate','cl_btc','vp_3crv'): P[k]={int(b):int(v,16) for b,v in zip(g.block,g.val)}
    elif k in('eth','erc20'): Bal[k]={(a,t,int(b)):int(v,16) for a,t,b,v in zip(g.addr,g.token,g.block,g.val)}
def px(sym,B):
    """USD per whole token at block B or None"""
    eth=P['cl_eth'][B]/1e8
    if sym in STABLE: return 1.0
    if sym in('WETH','ETH','stETH','eETH'): return eth
    if sym in('WBTC',): return P['cl_btc'][B]/1e8
    if sym=='3Crv': return P['vp_3crv'][B]/1e18  # x ~1 USD per 3pool underlying stable   # stETH~ETH assumption
    if sym=='wstETH': return eth*P['wst_per'][B]/1e18
    if sym=='rETH': return eth*P['reth_rate'][B]/1e18
    return None
def val(token,amt,B):
    if token=='ETH': return amt/1e18*px('ETH',B),None
    dec=int(tok.loc[token,'decimals']);sym=tok.loc[token,'symbol'];p=px(sym,B)
    return (amt/10**dec*p if p is not None else None),sym

rc=pd.read_parquet(RAW+'/receipts.parquet').set_index('tx')
bl=pd.read_parquet(RAW+'/blocks.parquet').set_index('block')
trc=pd.read_parquet(RAW+'/traces_ethcalls.parquet').set_index('tx')
ev=[]
for f in sorted(glob.glob(RAW+'/bold_redemption_logs_branch*.parquet')):
    d=pd.read_parquet(f);d['token']='BOLD';d['branch']=int(f.split('branch')[1][0]);ev.append(d)
d=pd.read_parquet(RAW+'/lusd_redemption_logs.parquet');d['token']='LUSD';d['branch']=-1;ev.append(d)
ev=pd.concat(ev,ignore_index=True)
def words(h): h=h[2:];return [int(h[i:i+64],16) for i in range(0,len(h),64)]
rows=[]
for tx,g in ev.groupby('tx'):
    x=rc.loc[tx];B=int(x.block);tk=g.token.iloc[0];b=bl.loc[B]
    eth=P['cl_eth'][B]/1e8
    att=act=0;fee_usd=0;out_usd=0;fee_units={};out_units={}
    for _,e in g.iterrows():
        w=words(e.data);att+=w[0]/1e18;act+=w[1]/1e18
        if tk=='BOLD':
            pr=w[4]/1e18;fee_usd+=w[3]/1e18*pr;out_usd+=w[2]/1e18*pr
            c=BR_COLL[e.branch];out_units[c]=out_units.get(c,0)+w[2]/1e18;fee_units[c]=fee_units.get(c,0)+w[3]/1e18
        else:
            fee_usd+=w[3]/1e18*eth;out_usd+=w[2]/1e18*eth;out_units['eth']=w[2]/1e18;fee_units['eth']=w[3]/1e18
    logs=json.loads(x.logs)
    sw=[(l['a'],SWAPS[l['t'][0]]) for l in logs if l['t'] and l['t'][0] in SWAPS]
    venues={a for a,_ in sw}|{'0x000000000004444c5dc75cb358380d2e3de08a90','0xba12222222228d8ba445958a75a0704d566bf2c8','0xba1333333333a1ba1108e8412f11850a5c319ba9'} if sw else set()
    taddr=BOLD if tk=='BOLD' else LUSD
    bought=sum(int(l['d'],16) for l in logs if l['t'] and l['t'][0]==TR and l['a']==taddr and '0x'+l['t'][1][-40:] in venues and '0x'+l['t'][2][-40:]!='0x'+'0'*40) if sw else 0
    cls='atomic_buy' if bought>0 else ('swap_no_token_buy' if sw else 'plain')
    A=[x['from']]+([x.to] if x.to and x.to not in PROTO and x.to not in INFRA and x.to!=x['from'] else [])
    # flows
    flows={};
    for l in logs:
        if l['t'] and l['t'][0]==TR and len(l['t'])==3:
            f='0x'+l['t'][1][-40:];t='0x'+l['t'][2][-40:];a=int(l['d'],16)
            if t in A and f not in A: flows[l['a']]=flows.get(l['a'],0)+a
            if f in A and t not in A: flows[l['a']]=flows.get(l['a'],0)-a
    for l in logs:
        if l['a']==WETHA and l['t'] and l['t'][0] in(WDEP,WWD) and len(l['t'])==2:
            who='0x'+l['t'][1][-40:];a=int(l['d'],16)
            if who in A: flows[WETHA]=flows.get(WETHA,0)+(a if l['t'][0]==WDEP else -a)
    cb=0;nat=0
    for f,t,v,ty in json.loads(trc.loc[tx].eth_calls):
        if ty not in ('CALL','CREATE','CREATE2','SELFDESTRUCT','SUICIDE'): continue  # delegatecall frames repeat the value, not a transfer
        if t==b.miner: cb+=v
        if t in A and f not in A: nat+=v
        if f in A and t not in A: nat-=v
    flows['ETH']=nat
    fl_usd=0;unv=[]
    for t,a in flows.items():
        if a==0: continue
        v,s=val(t,a,B)
        if v is None: unv.append(f"{tok.loc[t,'symbol']}:{a/10**int(tok.loc[t,'decimals']):.6g}")
        else: fl_usd+=v
    gas=int(x.gasUsed)*int(x.effGasPrice)/1e18;base=int(x.gasUsed)*int(b.baseFee)/1e18;prio=gas-base
    # balances
    bal_usd=0;bunv=[];toks=set(t for t in flows if t!='ETH')
    for a in A:
        for kind,t in [('eth','')]+[('erc20',t) for t in toks]:
            k0=(a,t,B-1);k1=(a,t,B)
            src=Bal[kind]
            if k0 in src and k1 in src:
                dv=src[k1]-src[k0]
                if dv==0: continue
                v,s=val('ETH' if kind=='eth' else t,dv,B)
                if v is None: bunv.append(s)
                else: bal_usd+=v
    rows.append(dict(token=tk,tx=tx,block=B,ts=int(b.ts),txi=int(x.txi),ntx_block=int(b.ntx),first_in_block=int(x.txi)==0,**{'from':x['from'],'to':x.to},
        n_events=len(g),attempted=att,redeemed=act,fee_usd=fee_usd,fee_rate=(fee_usd/(fee_usd+out_usd) if fee_usd+out_usd>0 else None),coll_out_usd=out_usd,
        coll_out=json.dumps(out_units),coll_fee=json.dumps(fee_units),
        gasUsed=int(x.gasUsed),effGasPrice_gwei=int(x.effGasPrice)/1e9,baseFee_gwei=int(b.baseFee)/1e9,gas_eth=gas,base_fee_eth=base,priority_fee_eth=prio,
        coinbase_eth=cb/1e18,eth_usd=eth,gas_usd=gas*eth,priority_usd=prio*eth,coinbase_usd=cb/1e18*eth,
        n_swaps=len(sw),swap_venues=",".join(sorted({n for _,n in sw})),class_=cls,token_bought_dex=bought/1e18,
        flows_gross_usd=fl_usd,pnl_flows_usd=fl_usd-gas*eth,flows_unvalued=";".join(unv),
        pnl_bal_usd=bal_usd,bal_unvalued=",".join(bunv),selector=x.input4,gas_total_usd=gas*eth+cb/1e18*eth))
df=pd.DataFrame(rows).rename(columns={'class_':'class'})
df.to_parquet(RAW+'/tx_level.parquet')
print(df.groupby(['token','class']).agg(n=('tx','size'),vol=('redeemed','sum'),flows=('pnl_flows_usd','sum'),bal=('pnl_bal_usd','sum'),cb=('coinbase_usd','sum')))
print((df.flows_unvalued!='').sum(),(df.bal_unvalued!='').sum())
