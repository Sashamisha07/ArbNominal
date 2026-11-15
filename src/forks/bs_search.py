#!/usr/bin/env python3 -I
"""Read-only: Blockscout /api/v2/search for Liquity-v2 contract names on several chains."""
import json,sys,urllib.request
HOSTS=sys.argv[1:] or ['flare-explorer.flare.network','unichain.blockscout.com','explorer.inkonchain.com','explorer.mode.network','explorer.hemi.xyz','megaeth.blockscout.com','explorer.plume.org','rootstock.blockscout.com','gnosis.blockscout.com','optimism.blockscout.com','scroll.blockscout.com','plume.blockscout.com','explorer.katanarpc.com']
class NR(urllib.request.HTTPRedirectHandler): pass
op=urllib.request.build_opener(NR)
for h in HOSTS:
    for q in ('CollateralRegistry','BoldToken','TroveManager','AddRemoveManagers','CollSurplusPool','HintHelpers'):
        try:
            r=json.load(op.open(urllib.request.Request(f'https://{h}/api/v2/search?q={q}',headers={'user-agent':'curl/8'}),timeout=20))
        except Exception as e:
            print(h,q,'ERR',str(e)[:60]); break
        for i in r.get('items',[]):
            if i.get('type') in('contract','address') and i.get('address_hash'):
                print(h,q,i.get('name'),i['address_hash'],i.get('is_smart_contract_verified'))
