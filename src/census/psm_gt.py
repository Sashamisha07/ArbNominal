import requests,time
def pools(net,addr,n=6):
    for i in range(3):
        r=requests.get(f'https://api.geckoterminal.com/api/v2/networks/{net}/tokens/{addr}/pools?page=1',timeout=30)
        if r.status_code==429:time.sleep(8);continue
        try:
            out=[]
            for p in r.json().get('data',[])[:n]:
                a=p['attributes'];out.append((a['name'],round(float(a['reserve_in_usd'])),p['relationships']['dex']['data']['id']))
            return out
        except Exception as e:return 'ERR'+str(r.status_code)
    return 'ERR429'
