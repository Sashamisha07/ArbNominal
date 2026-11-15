#!/usr/bin/env python3 -I
"""Read-only: for each DefiLlama stablecoin token on a set of EVM chains, eth_call collateralRegistryAddress() (Liquity v2 BoldToken getter)."""
import json,glob,sys,concurrent.futures as cf,urllib.request
from Crypto.Hash import keccak
RPC={'sonic':'https://rpc.soniclabs.com','berachain':'https://rpc.berachain.com','saga':'https://sagaevm.jsonrpc.sagarpc.io','flare':'https://flare-api.flare.network/ext/C/rpc','plasma':'https://rpc.plasma.to','katana':'https://rpc.katana.network','unichain':'https://mainnet.unichain.org','linea':'https://rpc.linea.build','mantle':'https://rpc.mantle.xyz','sei':'https://evm-rpc.sei-apis.com','monad':'https://rpc.monad.xyz','megaeth':'https://mainnet.megaeth.com/rpc','ink':'https://rpc-gel.inkonchain.com','optimism':'https://mainnet.optimism.io','xdai':'https://rpc.gnosischain.com','bsc':'https://bsc-dataseed.binance.org','polygon':'https://polygon.drpc.org','taiko':'https://rpc.mainnet.taiko.xyz','hemi':'https://rpc.hemi.network/rpc','core':'https://rpc.coredao.org','rsk':'https://public-node.rsk.co','plume_mainnet':'https://rpc.plume.org','mezo':'https://rpc-internal.mezo.org','avax':'https://api.avax.network/ext/bc/C/rpc','scroll':'https://rpc.scroll.io','swellchain':'https://swell.drpc.org','hyperliquid':'https://rpc.hyperliquid.xyz/evm','era':'https://mainnet.era.zksync.io','xlayer':'https://rpc.xlayer.tech','fraxtal':'https://rpc.frax.com','blast':'https://rpc.blast.io','soneium':'https://rpc.soneium.org','celo':'https://forno.celo.org','fantom':'https://rpc.ftm.tools','kava':'https://evm.kava.io','metis':'https://andromeda.metis.io/?owner=1088','cronos':'https://evm.cronos.org','mode':'https://mainnet.mode.network','tempo':'','robinhood':'','pulse':'https://rpc.pulsechain.com'}
sel='0x'+keccak.new(digest_bits=256,data=b'collateralRegistryAddress()').hexdigest()[:8]
def call(rpc,addr,data):
    req=urllib.request.Request(rpc,json.dumps({"jsonrpc":"2.0","id":1,"method":"eth_call","params":[{"to":addr,"data":data},"latest"]}).encode(),{'content-type':'application/json','user-agent':'curl/8'})
    try:
        return json.load(urllib.request.urlopen(req,timeout=15))
    except Exception as e: return {'error':str(e)}
jobs=[]
for f in glob.glob(sys.argv[1]+'/*.json'):
    d=json.load(open(f))
    for ch,v in d.get('chainConfig',{}).get('chains',{}).items():
        if ch in RPC and RPC[ch]:
            for a in v.get('issued',[]):
                if a.startswith('0x') and len(a)==42: jobs.append((d['name'],ch,a))
print(len(jobs),'tokens',sel,file=sys.stderr)
def run(j):
    r=call(RPC[j[1]],j[2],sel); return j,r
with cf.ThreadPoolExecutor(10) as ex:
    for j,r in ex.map(run,jobs):
        res=r.get('result')
        if res and len(res)==66 and res!='0x'+'0'*64:
            print('HIT',j,'registry=0x'+res[-40:])
        elif 'error' in r and 'revert' not in json.dumps(r).lower() and 'execution' not in json.dumps(r).lower():
            print('ERR',j,str(r)[:100])
