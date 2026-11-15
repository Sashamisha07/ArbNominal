import requests,json,sys,time
RPC={'eth':'https://ethereum-rpc.publicnode.com','base':'https://mainnet.base.org','arbitrum':'https://arb1.arbitrum.io/rpc'}
C={
'eth':{'sDAI':'0x83F20F44975D03b1b09e64809B757c47f942BEeA','sUSDS':'0xa3931d71877C0E7a3148CB7Eb4463524FEc27fbD','scrvUSD':'0x0655977FEb2f289A4aB78af67BAB0d17aAb84367','sfrxUSD':'0xcf62F905562626CfcDD2261162a51fd02Fc9c5b6','sFRAX':'0xA663B02CF0a4b149d2aD41910CB81e23e1c41c32','sfrxETH':'0xac3E018457B222d93114458476f3E3416Abbe38F','sDOLA':'0xb45ad160634c528Cc3D2926d9807104FA3157305','wUSDM':'0x57F5E098CaD7A3D1Eed53991D4d66C45C9AF7812','stUSD':'0x0022228a2cc5E7eF0274A7Baa600d44da5aB5776','waEthUSDC':'0xD4fa2D31b7968E448877f69A96DE69f5de8cD23E','waEthUSDT':'0x7Bc3485026Ac48b6cf9BaF0A377477Fff5703Af8','waEthWETH':'0x0bfc9d54Fc184518A81162F8fB99c2eACa081202','steakUSDC':'0xBEEF01735c132Ada46AA9aA4c54623cAA92A64CB','gtUSDC':'0xdd0f28e19C1780eb6396170735D45153D261490d','yvUSDC':'0xBe53A109B494E5c9f97b9Cd39Fe969BE68BF6204','sUSDe':'0x9D39A5DE30e57443BfF2A8307A4256c8797A3497','wstETH':'0x7f39C581F595B53c5cb19bD0b3f8dA6c935E2Ca0','ETHx':'0xA35b1B31Ce002FBF2058D22F30f95D405200A15b','savUSD':'0x0000000000000000000000000000000000000000'},
'base':{'sUSDS':'0x5875eEE11Cf8398102FdAd704C9E96607675467a','sUSDC':'0x3128a0F7f0ea68E7B7c9B00AFa7E41045828e858','steakUSDC':'0xbeeF010f9cb27031ad51e3333f9aF9C6B1228183','mUSDC':'0xEdc817A28E8B93B03976FBd4a3dDBc9f7D176c22','wUSDM':'0x57F5E098CaD7A3D1Eed53991D4d66C45C9AF7812','wsuperOETHb':'0x7FcD174E80f264448ebEE8c88a7C4476AAF58Ea6'},
'arbitrum':{'sUSDS':'0xdDb46999F8891663a8F2828d25298f70416d7610','sUSDC':'0x940098b108fB7D0a7E374f6eDED7760787464609','wUSDM':'0x57F5E098CaD7A3D1Eed53991D4d66C45C9AF7812'}}
def call(n,a,sel,args=''):
    try:
        r=requests.post(RPC[n],json={'jsonrpc':'2.0','id':1,'method':'eth_call','params':[{'to':a,'data':sel+args},'latest']},timeout=20).json()
        return r.get('result')
    except Exception as e: return None
def s(h):
    try:
        b=bytes.fromhex(h[2:]);l=int.from_bytes(b[32:64],'big');return b[64:64+l].decode()
    except: return '?'
def i(h):
    try:return int(h,16)
    except:return None
out={}
for n,d in C.items():
    for k,a in d.items():
        if a.endswith('0'*40):continue
        sym=s(call(n,a,'0x95d89b41') or '0x')
        asset=call(n,a,'0x38d52e0f'); dec=i(call(n,a,'0x313ce567') or '0x')
        ta=i(call(n,a,'0x01e1d114')); ts=i(call(n,a,'0x18160ddd'))
        one=10**(dec or 18)
        cta=i(call(n,a,'0x07a2d13a','%064x'%one))
        pr=i(call(n,a,'0x4cdad506','%064x'%one))
        mr=i(call(n,a,'0xd905777e','%064x'%int('0x000000000000000000000000000000000000dEaD',16)))
        # pools
        pools=[]
        try:
            g=requests.get(f'https://api.geckoterminal.com/api/v2/networks/{n}/tokens/{a}/pools',timeout=20)
            for p in g.json().get('data',[])[:5]:
                at=p['attributes'];pools.append((at['name'],p['relationships']['dex']['data']['id'],float(at['reserve_in_usd'] or 0)))
            time.sleep(2.2)
        except Exception as e: pools=[('err',str(e)[:30],0)]
        out[f'{n}:{k}']=dict(addr=a,sym=sym,asset=asset and '0x'+asset[-40:],dec=dec,ta=ta,ts=ts,cta=cta,pr=pr,mr=mr,pools=pools)
        print(n,k,json.dumps(out[f'{n}:{k}']),flush=True)
json.dump(out,open('/home/user/src/census/probe.json','w'))
