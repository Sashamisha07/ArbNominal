import requests,time
for k,a in {'sDOLA':'0xb45ad160634c528Cc3D2926d9807104FA3157305','sFRAX':'0xA663B02CF0a4b149d2aD41910CB81e23e1c41c32','steakUSDC':'0xBEEF01735c132Ada46AA9aA4c54623cAA92A64CB'}.items():
    time.sleep(15)
    r=requests.get(f'https://api.geckoterminal.com/api/v2/networks/eth/tokens/{a}/pools',timeout=20)
    print(k,r.status_code,[(p['attributes']['name'],p['relationships']['dex']['data']['id'],p['attributes']['reserve_in_usd']) for p in r.json().get('data',[])[:5]])
