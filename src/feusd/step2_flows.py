# Step 2: per-redemption-tx PnL by method (a) flows from receipts' Transfer logs and native transfers (traces), (b) balances before/after (eth_call balanceOf at B-1 and B).
import json
from lib import *
T_TR='0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
T_FL='0xc76f1b4f'   # Morpho Blue FlashLoan(caller,token,assets)
STAB={TOK['USDT0']:6,TOK['USDC']:6,TOK['USDHL']:6,TOK['USDe']:18}
Z='0x'+'0'*40
def main():
    R=pd.read_parquet(f'{RAW}/redemption_receipts.parquet'); L=pd.read_parquet(f'{RAW}/redemption_receipt_logs.parquet')
    NT=pd.read_parquet(f'{RAW}/redemption_native_transfers.parquet').set_index('txhash').native.apply(json.loads)
    H=cached_blocks(list(R.block)+[b-1 for b in R.block])
    tmaddr={v:k for k,v in TMS.items()}
    rows=[];tokflows=[]
    for r in R.itertuples():
        l=L[L.txhash==r.txhash]
        # redemption event per branch (Felix TM event topic 0xc8f82a38: attempted, actual, collateralSent, fee, price)
        ev=l[l.topic0.str.startswith('0xc8f82a38')]
        Pw=Pst=None;redeemed=0.0;coll={}
        for e in ev.itertuples():
            d=e.data[2:]; f=[int(d[64*i:64*i+64],16) for i in range(5)]
            br=tmaddr.get(e.address); coll[br]=dict(actual=f[1]/1e18,sent=f[2]/1e18,fee=f[3]/1e18,price=f[4]/1e18); redeemed+=f[1]/1e18
            if br=='WHYPE': Pw=f[4]/1e18
            if br=='wstHYPE': Pst=f[4]/1e18
        tr=l[l.topic0==T_TR]
        S={r.frm,r.to}
        emit=set(l.address)
        # beneficiaries: non-log-emitting recipients of transfers from the bot EOA/contract (profit sweeps to an owner wallet)
        for t in l[l.topic0==T_TR].itertuples():
            p=t.topics.split('|'); fr='0x'+p[1][-40:]; to_='0x'+p[2][-40:]
            if fr in (r.frm,r.to) and to_ not in emit and to_!=Z: S.add(to_)
        fl={}
        for t in tr.itertuples():
            p=t.topics.split('|'); fr='0x'+p[1][-40:]; to='0x'+p[2][-40:]; v=int(t.data,16)
            for addr_,sgn in ((fr,-1),(to,1)):
                if addr_ in S: fl[(addr_,t.address)]=fl.get((addr_,t.address),0)+sgn*v
        atomic=bool((l.topic0.str.startswith(T_FL)).any())
        swaps=int((l.topic0=='0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67').sum()+(l.topic0=='0x8b3e96f2b889fa771c53c981b40daf005f63f637f1869f707052d15a3dd97140').sum())
        # native flows to/from S (excluding gas)
        nat=0
        for fr,to,v in NT[r.txhash]:
            if to in S: nat+=v
            if fr in S: nat-=v
        nat+= -r.value if r.value else 0
        usd=0.0;unk={}
        bytok={}
        for (ad,tok),v in fl.items(): bytok[tok]=bytok.get(tok,0)+v
        for tok,v in bytok.items():
            if tok in STAB: usd+=v/10**STAB[tok]
            elif tok==FEUSD.lower(): usd+=v/1e18
            elif tok==TOK['WHYPE'] and Pw: usd+=v/1e18*Pw
            elif tok==TOK['WSTHYPE'] and Pst: usd+=v/1e18*Pst
            else: unk[tok]=v
        if Pw: usd+=nat/1e18*Pw
        bf=int(H.loc[r.block,'basefee']); gas_h=r.gasUsed*r.effGasPrice/1e18
        rows.append(dict(txhash=r.txhash,block=r.block,txindex=r.txindex,frm=r.frm,to=r.to,sel=r.input[:10],gasUsed=r.gasUsed,effGasPrice=r.effGasPrice,basefee=bf,prio=r.effGasPrice-bf,gas_hype=gas_h,gas_usd=gas_h*(Pw or float('nan')),
                         P_whype=Pw,P_wst=Pst,redeemed=redeemed,redeemed_whype=coll.get('WHYPE',{}).get('actual',0),redeemed_wst=coll.get('wstHYPE',{}).get('actual',0),
                         fee_whype=(coll.get('WHYPE',{}).get('fee',0)/(coll.get('WHYPE',{}).get('fee',0)+coll.get('WHYPE',{}).get('sent',1e-30))) if 'WHYPE' in coll else None,
                         atomic=atomic,S=json.dumps(sorted(S)),tokens=json.dumps(sorted(set(tr.address))),n_swaps=swaps,flow_gross_usd=usd,flow_unknown_tokens=json.dumps({k:str(v) for k,v in unk.items()}),native_net_hype=nat/1e18,coinbase_payment=0))
    D=pd.DataFrame(rows); D['pnl_flow_usd']=D.flow_gross_usd-D.gas_usd
    D.to_parquet(f'{OUT}/step2_flows.parquet'); print(D.describe().T.head(30))
if __name__=='__main__': main()
