import csv
H="network,token,token_address,class,redeem_contract,redeem_function,rate_formula,fee_type,fee_details,limits,dex_pools,dex_depth_usd,hypersync,tvl_or_supply_usd,status,notes".split(',')
RF="redeemCollateral(uint256 _boldAmount,uint256 _maxIterationsPerCollateral,uint256 _maxFeePercentage)"
RATE="1 token burned -> $1 of collateral at oracle redemption price, split across branches pro-rata to each branch's unbacked debt (branch debt minus SP deposits); only branches with TCR>=SCR and not shut down; within a branch lowest-interest-rate troves first; total per call truncated to sum of unbacked"
FEE="baseRate dynamic (+floor)"
def fd(floor,extra=""): return f"redemptionRate=min(100%, REDEMPTION_FEE_FLOOR({floor}) + baseRate'); baseRate'=baseRate*0.998076443575628800^minutes_since_lastFeeOp (~6h half-life) + redeemed/totalSupply (BETA=1); fee taken in collateral; maxFee arg must be in [floor,100%]. {extra}"
LIM="Per-branch redeemable=false if shutdown or TCR<SCR; zombie troves (debt<MIN_DEBT after partial redemption) handled sequentially; no pause flag; no min redeem amount (>0)"
def row(**k): return {h:k.get(h,'') for h in H}
R=[]
R.append(row(network='ethereum',token='BOLD',token_address='0x6440f144b7e50D6a8439336510312d2F54beB01D',**{'class':'liquity_v2'},
 redeem_contract='CollateralRegistry 0xf949982b91c8c61e952b3ba942cbbfaef5386684',redeem_function=RF,rate_formula=RATE,fee_type=FEE,
 fee_details=fd('0.5%','Verified from Sourcify source (Constants.sol). On-chain now: baseRate=0.49%, rate with decay=0.893%, rate for 0.1% of supply=0.99%, for 1% of supply=1.89%'),
 limits=LIM+"; MIN_DEBT=2000 BOLD; SCR WETH 110%/LST 120%. Branches (on-chain now, unbacked BOLD): WETH 2.34M, wstETH 12.77M, rETH 0 => max ~15.1M BOLD redeemable per call; BOLD above that is not redeemed (truncated)",
 dex_pools="Curve BOLD/USDC 0xefc6516323fbd28e80b85a497b65a86243a54b3e $7.97M; UniV4 BOLD/USDC 0.05% 0x5d0ed526...f893 $3.40M; UniV3 BOLD/USDC 0.05% 0x1e4dbb639ebbf725fd243a6190df5440ee38740e $1.40M; Aero-slipstream BOLD/USDC 0x82ccbb91c69e75037bb972f28cc01e704e325362 $1.11M; UniV4 BOLD/ETH 0.3% $0.65M; Curve BOLD/LUSD 0x7ed17e037b7d88a8270c89b3afa9c38e5218f12b $0.63M",
 dex_depth_usd='~15.8M (sum of top-20 GT pools; GT price 0.998)',hypersync='yes (eth.hypersync.xyz)',tvl_or_supply_usd='supply 35.81M BOLD; DefiLlama TVL ~73.9M',status='candidate',
 notes='Reference deployment. Collateral paid in WETH/wstETH (rETH only if unbacked>0). wstETH branch dominates unbacked. Oracle price used = branch redemption price (min/max of market & canonical for LSTs)'))
# nerite
R.append(row(network='arbitrum',token='USND',token_address='0x4ecf61a6c2FaB8A047CEB3B3B263B401763e9D49',**{'class':'liquity_v2'},
 redeem_contract='CollateralRegistry 0x7f7fbc2711c0d6e8ef757dbb82038032dd168e68',redeem_function=RF,rate_formula=RATE,fee_type=FEE,
 fee_details=fd('0.55% (Nerite changed it)','Verified Sourcify. On-chain now: baseRate=0.148%, rate w/ decay=0.669%, +0.1% supply=0.77%, +1% supply=1.67%'),
 limits=LIM+"; MIN_DEBT=500 USND; 8 branches (WETH,wstETH,rETH,rsETH,weETH,ARB,COMP,tBTC); branches 5 (ARB? idx5) and 6 (COMP) shut down; unbacked now ~16.4k of 27k supply (WETH 15.2k). Registry adds governor debt-limit functions only; redemption logic identical to BOLD",
 dex_pools="Bunni USND/USDC 0x75c55eda...b3b $154k; Bunni BOLD/USND 0x2edd6d97...cdf87 $63k; UniV3 USND/USDC 1% 0x2068f396375eb53c7100c3c103942f6bd135fd95 $5.6k; Balancer v3 USND/USDC $2.3k; Camelot USND/WETH $1.9k; UniV3 0.05% $1.1k",
 dex_depth_usd='~230k total (USDC pairs ~165k)',hypersync='yes (arbitrum.hypersync.xyz)',tvl_or_supply_usd='supply 27.0k USND; DefiLlama TVL ~49k',status='drop',
 notes='Tiny: only ~16k USND redeemable and ~$154k Bunni depth, gas/fee floor 0.55% vs edge; revisit if supply grows. Could stay as low-priority candidate'))
R.append(row(network='ethereum',token='USDaf',token_address='0x9cf12ccd6020b6888e4d4c4e4c7aca33c1eb91f8',**{'class':'liquity_v2'},
 redeem_contract='CollateralRegistry 0x33d68055cd54061991b2e98b9ab326ffce4d60fe',redeem_function=RF,rate_formula=RATE,fee_type=FEE,
 fee_details=fd('0.5%','Sourcify source identical to BOLD CollateralRegistry. On-chain now: baseRate=0.14%, rate w/ decay=0.514%, +0.1% supply=0.61%, +1% supply=1.51%'),
 limits=LIM+"; MIN_DEBT=2000 USDaf; 6 branches (ysyBOLD,scrvUSD,sUSDS,sfrxUSD,tBTC,WBTC18); collateral are yield-bearing stable wrappers (redeemer receives ERC4626 shares, e.g. sUSDS/scrvUSD/sfrxUSD/ysyBOLD) and tBTC/WBTC; unbacked now ~159k of 187k supply (ysyBOLD branch 114k)",
 dex_pools="UniV4 USDaf/USDT 0.05% 0xcd799508...f1e8 $86k; Curve USDaf/frxUSD 0x20d4c49a873eaeff76efbd0cf19002f6e19ef52c $40k; Curve fxUSD/USDC/USDaf/BOLD 0x8b878afe454e31cf0a79c6d7cf2f077dd286c12f $29k; Curve USDaf/scrvUSD $9k; Balancer v3 BOLD/USDaf/waUSDT/waUSDC 0x38ebe0c5a3e12592a075fc91eb602fe41a491d6b $282k",
 dex_depth_usd='~449k total (GT); GT price 0.988 (trades ~1.2% below peg at time of query)',hypersync='yes',tvl_or_supply_usd='supply 186.8k USDaf; DefiLlama TVL ~309k',status='candidate',
 notes='Small size but already near/below peg; collateral wrappers need extra sell leg (ERC4626 redeem or DEX). Note USDaf v1 (0x85e30b8b..., Llama id 273, supply 2.6k) is a different legacy system, not included'))
R.append(row(network='hyperevm',token='feUSD',token_address='0x02c6a2fA58cC01A18B8D9E00eA48d65E4dF26c70',**{'class':'liquity_v2'},
 redeem_contract='CollateralRegistry (proxy) 0x9de1e57049c475736289cb006212f3e1dce4711b, impl 0xd06dfc33388d2c71a50eadd2a312b0dca9e17672',redeem_function="redeemCollateral(uint256 _feUSDAmount,uint256 _maxIterationsPerCollateral,uint256 _maxFeePercentage)",rate_formula=RATE,fee_type=FEE,
 fee_details=fd('0.5%','Verified Sourcify impl (flat file): same constants, BETA=1, decay factor same. On-chain now: baseRate=0.045%, rate w/ decay=0.502%, +0.1% supply=0.60%, +1% supply=1.50%'),
 limits=LIM+"; 4 branches (WHYPE, feUBTC, kHYPE, wstHYPE); only WHYPE branch has unbacked (2.65M of 8.5M supply) => max ~2.65M feUSD per call; fork has URGENT_REDEMPTION_BONUS 2% (shutdown path); registry upgradeable proxy (admin can change logic)",
 dex_pools="Curve feUSD/USDe 0xaa00bf46394774938922e282f6c4b07f5059651f $17.8k; HyperSwap v3 feUSD/WHYPE 0.3% 0xc53f8ea77fad9a896440675d4e21abe50f40321f $19.5k; HyperSwap v3 feUSD/USDXL $9.8k; feUSD/USDHL $8.6k; feUSD/USDT0 0x7d31b4a859d73532741cf19153cafe2c21ef03c4 $8.3k; ProjectX feUSD/USDT0 $5.2k",
 dex_depth_usd='~80k total (top-20 GT pools)',hypersync='yes (Hyperliquid chain id 999, hyperliquid.hypersync.xyz)',tvl_or_supply_usd='supply 8.51M feUSD; DefiLlama TVL ~18.5M',status='candidate',
 notes='Large redeemable base but thin DEX liquidity (~80k) limits flash size; WHYPE collateral sell side also on HyperEVM DEXs. DEX depth marginal vs 50k threshold'))
R.append(row(network='avalanche',token='AXD (Aesyx)',token_address='0x67ea3abd5cee0b99d743155051c191b09135f93c',**{'class':'liquity_v2'},
 redeem_contract='CollateralRegistry (TransparentUpgradeableProxy) 0xee192eea2e9e671e758a6566a9e1d48fc84977f1, impl 0xf007bd59e8bb37621110e19dddae2973c4e3e7b6',redeem_function=RF+" (selector via boldToken ABI assumed; impl unverified)",rate_formula=RATE,fee_type=FEE,
 fee_details="Impl not verified anywhere found; on-chain getters match Liquity v2: floor 0.5% (rateDecay=0.005 exactly), +1% supply=1.5% => BETA=1. baseRate stored 1.46% (stale: lastFeeOp Oct-2025, decays to floor on next op). Decay factor unverified (?)",
 limits="2 branches (sAVAX 507 debt, axBTCb 55.8k debt); redeemable capacity ~49.3k AXD; same TroveManager logic assumed (getUnbackedPortionPriceAndRedeemability works); proxy upgradeable",
 dex_pools="Pharaoh v3 AXD/USDC 0.05% 0xac8b3e6d6109a2b67f7170432fc41140adfab556 $38.4k; Blackhole v3 AXD/USDC 0.5% 0x5bfad13ba95cc71569dfd868f2e10fb5ea3a57ce $10.3k; others <$300",
 dex_depth_usd='~49k total',hypersync='yes (avalanche.hypersync.xyz)',tvl_or_supply_usd='supply 56.3k AXD',status='drop',
 notes='DEX depth <$50k and supply 56k; no redemption since Oct-2025 per lastFeeOperationTime. Contract names: symbol AXD. DefiLlama has no Aesyx protocol entry'))
R.append(row(network='scroll',token='USDQ (Quill)',token_address='0xdb9e8f82d6d45fff803161f2a5f75543972b229a',**{'class':'liquity_v2'},
 redeem_contract='CollateralRegistry (ERC1967 UUPS proxy) 0x358d90036e70542ae24b3813c0efecc1f8811442, impl 0xe7a22549c0faad72f888b3ef96b2e269ae704584',redeem_function=RF,rate_formula=RATE,fee_type=FEE,
 fee_details=fd('0.5%','Verified Sourcify impl. On-chain: stored baseRate=100% (stale, decays at 6h half-life; getRedemptionRateWithDecay=0.5%), +1% supply=1.5%'),
 limits=LIM+"; PLUS _requireSequencerUpAndOverGracePeriod (Scroll sequencer sentinel) on redeem; per-branch token caps; branch 3 (89.7k debt, price 0.0176) shut down; redeemable unbacked ~28k (branches 0,1)",
 dex_pools="Oku/Honeypop/Nuri USDC/USDQ & USDQ/WETH pools all ~$0-2",dex_depth_usd='~4 (effectively none)',hypersync='yes (scroll.hypersync.xyz)',tvl_or_supply_usd='supply 117.3k USDQ; DefiLlama TVL 78k',status='drop',
 notes='No DEX liquidity. A second USDQ token 0x6f2a1a886dbf8e36c4fa9f25a517861a930fbf3a (registry 0xcc4f29f9d1b03c8e77fc0057a120e2c370d6863d, supply 4.5k, also ~$3 pools) exists - older/test deployment, drop'))
R.append(row(network='swellchain',token='USDK (Orki)',token_address='0x0000bAa0b1678229863c0A941C1056b83a1955F5',**{'class':'liquity_v2'},
 redeem_contract='CollateralRegistry (proxy) 0xce9f80a0dcd51fb3dd4f0d6bec3afdcaea10c912, impl 0x3a1f03725b0a866c8346834c212119a07766bd43 (unverified on Sourcify)',redeem_function=RF,rate_formula=RATE,fee_type=FEE,
 fee_details="Floor 0.5% (rateDecay=0.005), +1% supply=1.5%, baseRate~0.0006%; decay factor unverified (?)",
 limits="5 branches; none currently redeemable (branch 3 holding 2.17k of 2.18k debt is shut down; others ~0 debt or redeemable=false)",
 dex_pools="none found on GeckoTerminal (404)",dex_depth_usd='0',hypersync='no (Swell chain indexing halted, historical only; swell.hypersync.xyz)',tvl_or_supply_usd='supply 2.18k USDK',status='drop',
 notes='Dead/near-empty; swellchain RPC used: swell.drpc.org'))
R.append(row(network='ethereum',token='ebUSD (Ebisu v2)',token_address='0x09fd37d9aa613789c517e76df1c53aece2b60df4',**{'class':'liquity_v2'},
 redeem_contract='? (token is ERC1967 proxy w/o collateralRegistryAddress getter; registry not resolved)',redeem_function='?',rate_formula='? presumed Liquity v2 style',fee_type='?',fee_details='?',limits='?',
 dex_pools="Curve frxUSD/ebUSD $200; Curve ebUSD/USDC $174; Ekubo ebUSD/BOLD $60",dex_depth_usd='<1k',hypersync='yes',tvl_or_supply_usd='supply 11.3k ebUSD',status='drop',notes='No DEX liquidity; DefiLlama Ebisu V2 TVL 0'))
R.append(row(network='sonic',token='Soneta',token_address='?',**{'class':'liquity_v2'},redeem_contract='?',redeem_function='?',rate_formula='?',fee_type='?',fee_details='?',limits='?',dex_pools='? none found',dex_depth_usd='?',hypersync='yes (sonic.hypersync.xyz)',tvl_or_supply_usd='?',status='drop',
 notes='Not found in DefiLlama protocols/stablecoins nor GeckoTerminal search (only an unrelated Solana soneta token); no on-chain address identified'))
R.append(row(network='berachain',token='NECT (Beraborrow)',token_address='0x1ce0a25d13ce4d52071ae7e02cf1f6606f4c79d3',**{'class':'liquity_v2 (?) - likely NOT v2',},redeem_contract='? token has no collateralRegistry getter; Beraborrow is Den-based (Prisma/Liquity v1 style, per-collateral DenManager redemption)',redeem_function='?',rate_formula='?',fee_type='?',fee_details='?',limits='?',
 dex_pools="Kodiak/BEX NECT/uniBTC 1% 0x7eb97ae1c857462ec47f9c45601568197ccbc116 $106k; NECT/HONEY 0.05% 0x56a5ac11... $55.6k; NECT/HONEY 0.01% 0x3400aa9d... $54.9k",dex_depth_usd='>=216k (3 pools)',hypersync='yes (berachain.hypersync.xyz)',tvl_or_supply_usd='supply 208.8k NECT; DefiLlama TVL 66k',status='drop',
 notes='Not a Liquity v2 fork as far as checked (assign to v1/Prisma-family census); no Berachain Liquity v2 fork found in DefiLlama'))
# bridged BOLD
for net,addr,sup,dep,hs,extra in [
 ('optimism','0x03569cc076654f82679c4ba2124d64774781b01d','74.1k BOLD on-chain (Llama 74.9k)','~112k (HAI/BOLD Curve, Velodrome BOLD/USDC, BOLD/LUSD; GT price oddly 1.24 - ignore)','yes',''),
 ('base','? (GT lists 0xdfd317c64dff87f43b9ef1fe68aa6561de567bba but supply=1e9 so probably not CCIP copy)','~19.4k per DefiLlama','? (GT pool BOLD/WETH $87k belongs to unverified token)','yes',''),
 ('arbitrum','?','~0.7k per DefiLlama','~4k (GT BOLD/WETH 1% pool, unverified token)','yes',''),
 ('avalanche','?','~2.0k per DefiLlama','?','yes',''),
 ('hyperevm','?','~1.0k per DefiLlama','~0.5k (USDT0/feUSD/BOLD pool)','yes',''),
 ('scroll','?','~15 per DefiLlama','0','yes','')]:
    R.append(row(network=net,token='BOLD (bridged, CCIP)',token_address=addr,**{'class':'liquity_v2'},redeem_contract='none - no redemption on this chain',redeem_function='n/a (redeem only on Ethereum CollateralRegistry)',rate_formula='n/a',fee_type='n/a',fee_details='n/a',limits='n/a',dex_pools='see dex_depth',dex_depth_usd=dep,hypersync=hs,tvl_or_supply_usd=sup,status='drop',notes='bridged copy without redemption on this chain; irrelevant for atomic redemption arb (Ethereum BOLD is the target)'))
with open('/home/user/data/partial/liquity_v2.csv','w',newline='') as f:
    w=csv.DictWriter(f,H);w.writeheader();w.writerows(R)
print(len(R))
