#!/usr/bin/env python3 -I
"""usage: dex_depth.py TOKEN_ADDR [gt_network] ; DexScreener token pairs + GeckoTerminal token pools (read-only)"""
import json,sys,urllib.request,time
a=sys.argv[1]
def get(u):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'user-agent':'curl/8','accept':'application/json'}),timeout=25))
        except Exception as e:
            err=str(e); time.sleep(6)
    return {'error':err}
d=get('https://api.dexscreener.com/latest/dex/tokens/'+a)
tot=0
for p in d.get('pairs') or []:
    l=(p.get('liquidity') or {}).get('usd') or 0
    print('DS',p['chainId'],p['dexId'],p['pairAddress'],p['baseToken']['symbol']+'/'+p['quoteToken']['symbol'],l,p.get('priceUsd')); tot+=l
print('DS total',tot)
if len(sys.argv)>2:
    g=get(f'https://api.geckoterminal.com/api/v2/networks/{sys.argv[2]}/tokens/{a}/pools?page=1')
    if 'data' in g:
        t=0
        for p in g['data']:
            r=float(p['attributes']['reserve_in_usd'] or 0); t+=r
            print('GT',p['attributes']['name'],p['attributes']['address'],r)
        print('GT total',t)
    else: print('GT',str(g)[:150])
