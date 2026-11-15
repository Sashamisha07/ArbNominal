"""On-chain quotes at a historical block (eth_call): buy USDaf, unwind collateral to USD stables.
All amounts are human units. USDC = USDT = $1 assumption (flash-loan asset)."""
from rpc import *
USDAF = '0x9cf12ccd6020b6888e4d4c4e4c7aca33c1eb91f8'; USDC = '0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48'; USDT = '0xdac17f958d2ee523a2206206994597c13d831ec7'
BOLD = '0x6440f144b7e50d6a8439336510312d2f54beb01d'; FRXUSD = '0xcacd6fd266af91b8aed52accc382b4e165586e29'; CRVUSD = '0xf939e0a03fb07f59a73314e73794be0e57ac1b4e'
WBTC = '0x2260fac5e5542a773aa44fbcfedf7c193bc2c599'; TBTC = '0x18084fba666a33d37592fa2633fd49a74dd93a88'; WBTC18 = '0xe065bc161b90c9c4bba2de7f1e194b70a3267c47'
STYBOLD = '0x23346b04a7f55b8760e5860aa5a77383d63491cd'; YBOLD = '0x9f4330700a36b29952869fac9b33f45eedd8a3d8'
SUSDS = '0xa3931d71877c0e7a3148cb7eb4463524fec27fbd'; SFRXUSD = '0xcf62f905562626cfcdd2261162a51fd02fc9c5b6'; SCRVUSD = '0x0655977feb2f289a4ab78af67bab0d17aab84367'
C4 = '0x8b878afe454e31cf0a79c6d7cf2f077dd286c12f'      # fxUSD(0) USDC(1) USDaf(2) BOLD(3)
CFRX = '0x20d4c49a873eaeff76efbd0cf19002f6e19ef52c'    # USDaf(0) frxUSD(1)
CSCRV = '0x3be454c4391690ab4ddae3fb987c8147b8ecc08a'   # scrvUSD(0) USDaf(1)
C_BOLD_USDC = '0xefc6516323fbd28e80b85a497b65a86243a54b3e'  # BOLD(0) USDC(1)
C_FRX_USDT = '0xd6937ea8d33b0c21348f36f7895fde3054ba4927'   # frxUSD(0) USDT(1)
C_SFRX_FRX = '0xf292eb6c5dcb693eaaf392d0562a01c3710e5978'   # sfrxUSD(0) frxUSD(1)
C_WBTC_TBTC = '0xb7ecb2aa52aa64a717180e030241bc75cd946726'  # WBTC(0) tBTC(1)
C_USDC_CRVUSD = '0x4dece678ceceb27446b35c672dc7d61f30bad69e' # USDC(0) crvUSD(1)
C_FRX_CRVUSD = '0x13e12bb0e6a2f1a3d6901a59a9d585e89a6243e1'  # frxUSD(0) crvUSD(1)
V3Q = '0x61ffe014ba17989e743c5f6cb21bf9697530b21e'; V4Q = '0x52f0e24d1c21c8a0cb1e5a5dd6198556bd9e1203'
V3_TBTC_WBTC = 100; V3_WBTC_USDT = 500   # fee tiers of pools seen in bot txs (0x73a38006, 0x56534741)
CL_ETH = '0x5f4ec3df9cbd43714fe2740f5e3616155c5b8419'
def dy(pool, i, j, amt, din, dout, B):
    if amt <= 0: return 0.0
    r = call(pool, 'get_dy(int128,int128,uint256)', [i, j, int(amt * 10**din)], block=B)
    return u(r) / 10**dout if r and len(r) >= 66 else None
def v3(tin, tout, fee, amt, din, dout, B):
    if amt <= 0: return 0.0
    r = call(V3Q, 'quoteExactInputSingle((address,address,uint256,uint24,uint160))', [tin, tout, int(amt * 10**din), fee, 0], block=B)
    return words(r)[0] / 10**dout if r and len(r) >= 66 else None
def v4(c0, c1, fee, ts, zfo, amt, din, dout, B):
    if amt <= 0: return 0.0
    args = [0x20, c0, c1, fee, ts, 0, 1 if zfo else 0, int(amt * 10**din), 0x100, 0]
    r = call(V4Q, 'quoteExactInputSingle(((address,address,uint24,int24,address),bool,uint128,bytes))', args, block=B)
    return words(r)[0] / 10**dout if r and len(r) >= 66 else None
def c2a(vault, shares, B):  # ERC4626 convertToAssets / previewRedeem
    r = call(vault, 'previewRedeem(uint256)', [int(shares * 1e18)], block=B)
    return u(r) / 1e18 if r and len(r) >= 66 else None
def rate4626(vault, B, fn='convertToAssets(uint256)'):
    r = call(vault, fn, [10**18], block=B); return u(r) / 1e18 if r and len(r) >= 66 else None
def eth_usd(B): return words(call(CL_ETH, 'latestRoundData()', block=B))[1] / 1e8
# ---- buy side: USD stable in -> USDaf out, per venue
def buy_venues(B, usd):
    out = {}
    out['curve4_USDC'] = dy(C4, 1, 2, usd, 6, 18, B)
    out['v4_USDT'] = v4(USDAF, USDT, 500, 10, False, usd, 6, 18, B)
    frx = dy(C_FRX_USDT, 1, 0, usd, 6, 18, B)              # USDT -> frxUSD
    if not frx:
        c = dy(C_USDC_CRVUSD, 0, 1, usd, 6, 18, B); frx = dy(C_FRX_CRVUSD, 1, 0, c, 18, 18, B) if c else None
    out['curvefrx_USDT>frxUSD'] = dy(CFRX, 1, 0, frx, 18, 18, B) if frx else None
    crv = dy(C_USDC_CRVUSD, 0, 1, usd, 6, 18, B)           # USDC -> crvUSD -> deposit scrvUSD
    r = call(SCRVUSD, 'previewDeposit(uint256)', [int(crv * 1e18)], block=B) if crv else None
    sc = u(r) / 1e18 if r and len(r) >= 66 else None
    out['curvescrv_USDC>crvUSD>scrvUSD'] = dy(CSCRV, 0, 1, sc, 18, 18, B) if sc else None
    return out
# ---- sell side: collateral -> USD (best of known routes); returns (usd, route)
def unwind(sym, q, B):
    if q <= 0: return 0.0, ''
    cands = {}
    if sym == 'ysyBOLD':
        yb = c2a(STYBOLD, q, B); bold = c2a(YBOLD, yb, B) if yb else None
        if bold:
            cands['stRedeem>yRedeem>BOLD>curveUSDC'] = dy(C_BOLD_USDC, 0, 1, bold, 18, 6, B)
            cands['stRedeem>yRedeem>BOLD>v4USDaf?'] = None
    elif sym == 'sUSDS':
        usds = c2a(SUSDS, q, B)
        cands['redeem>USDS>LitePSM(tout=0)>USDC'] = usds  # tout checked = 0 on Nov-2026; assumes PSM USDC liquidity
    elif sym == 'sfrxUSD':
        f1 = c2a(SFRXUSD, q, B); f2 = dy(C_SFRX_FRX, 0, 1, q, 18, 18, B)
        for k, f in (('redeem', f1), ('curve', f2)):
            if f:
                cands[f'{k}>frxUSD>curveUSDT'] = dy(C_FRX_USDT, 0, 1, f, 18, 6, B)
                c = dy(C_FRX_CRVUSD, 0, 1, f, 18, 18, B)
                if c: cands[f'{k}>frxUSD>crvUSD>curveUSDC'] = dy(C_USDC_CRVUSD, 1, 0, c, 18, 6, B)
    elif sym == 'scrvUSD':
        c = c2a(SCRVUSD, q, B)
        if c: cands['redeem>crvUSD>curveUSDC'] = dy(C_USDC_CRVUSD, 1, 0, c, 18, 6, B)
    elif sym in ('tBTC', 'WBTC18'):
        ws = []
        if sym == 'tBTC':
            ws.append(('curveTBTC/WBTC', dy(C_WBTC_TBTC, 1, 0, q, 18, 8, B)))
            ws.append(('v3TBTC/WBTC', v3(TBTC, WBTC, V3_TBTC_WBTC, q, 18, 8, B)))
        else: ws.append(('unwrapWBTC18', q))
        for k, wq in ws:
            if wq: cands[f'{k}>v3WBTC/USDT'] = v3(WBTC, USDT, V3_WBTC_USDT, wq, 8, 6, B)
    cands = {k: v for k, v in cands.items() if v}
    if not cands: return None, 'no-route'
    k = max(cands, key=cands.get); return cands[k], k
