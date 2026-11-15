#!/usr/bin/env python3 -I
"""usage: call_getters.py RPC ADDR sig [sig...] ; read-only eth_call of no-arg getters, prints raw word(s)"""
import json,sys,urllib.request
from Crypto.Hash import keccak
rpc,a=sys.argv[1:3]
for sg in sys.argv[3:]:
    d='0x'+keccak.new(digest_bits=256,data=sg.encode()).hexdigest()[:8]
    req=urllib.request.Request(rpc,json.dumps({"jsonrpc":"2.0","id":1,"method":"eth_call","params":[{"to":a,"data":d},"latest"]}).encode(),{'content-type':'application/json','user-agent':'curl/8'})
    try: print(sg,json.load(urllib.request.urlopen(req,timeout=20)))
    except Exception as e: print(sg,'ERR',e)
