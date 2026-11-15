import requests,sys,time
def pools(net,addr):
    for _ in range(3):
        r=requests.get(f"https://api.geckoterminal.com/api/v2/networks/{net}/tokens/{addr}/pools?page=1",timeout=40)
        if r.status_code==429: time.sleep(10);continue
        if r.status_code!=200: return r.status_code
        return [(p["attributes"]["name"],p["relationships"]["dex"]["data"]["id"],p["attributes"]["address"],round(float(p["attributes"]["reserve_in_usd"] or 0))) for p in r.json()["data"]]
for a in sys.argv[1:]:
    n,ad=a.split(":",1);print(n,ad);r=pools(n,ad)
    print(r if isinstance(r,int) else "\n".join(f"  {x}" for x in r[:6]));time.sleep(3)
