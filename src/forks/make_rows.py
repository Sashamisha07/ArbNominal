#!/usr/bin/env python3 -I
"""Writes /home/user/data/partial/liquity_v2_more.csv (values gathered by probe_tokens.py, inspect_v2.py, dex_depth.py, bs_search.py on 2026-11-14)."""
import csv
COLS="network,token,token_address,class,redeem_contract,redeem_function,rate_formula,fee_type,fee_details,limits,dex_pools,dex_depth_usd,hypersync,tvl_or_supply_usd,status,notes".split(',')
FN="redeemCollateral(uint256 _boldAmount,uint256 _maxIterationsPerCollateral,uint256 _maxFeePercentage)"
RF="1 token burned -> $1 of collateral at oracle redemption price, split across branches pro-rata to each branch's unbacked debt; only branches with TCR>=SCR and not shut down; lowest-interest-rate troves first; per call truncated to sum of unbacked"
FEE="baseRate dynamic (+floor)"
rows=[]
def R(**k):
    d={c:'?' for c in COLS}; d['class']='liquity_v2'; d.update(k); rows.append(d)
def NF(net,hs,notes): R(network=net,token='?',token_address='?',redeem_contract='?',redeem_function='?',rate_formula='?',fee_type='?',fee_details='?',limits='?',dex_pools='?',dex_depth_usd='?',hypersync=hs,tvl_or_supply_usd='?',status='not_found',notes=notes)

R(network='flare',token='CDP (Enosys Loans, "CDP Dollar")',token_address='0x6Cd3a5Ba46FA254D4d2E3C2B37350ae337E94a0F',
 redeem_contract='CollateralRegistry (TransparentUpgradeableProxy) 0x9474206bc035d03d142264fd9913d1d51246d3ac, impl 0x9cbB9b5376F2ecF281ff66BBA8fE2d70f48138F4 (verified on Flare Blockscout)',
 redeem_function=FN,rate_formula=RF,fee_type=FEE,
 fee_details="redemptionRate=min(100%, REDEMPTION_FEE_FLOOR + baseRate'); on-chain REDEMPTION_FEE_FLOOR=0.5%, DECAY_FACTOR=0.998076443575628800 (~6h half-life), BETA=1 (read from registry). Now: stored baseRate=0.53%, getRedemptionRateWithDecay=0.501%, getRedemptionRate=1.03%",
 limits="4 branches (FXRP, WFLR, stXRP, sFLR), none shut down, all redeemable=1. Unbacked now: FXRP 222.3k, WFLR 98.5k, stXRP 0, sFLR 91.4k => ~412.2k CDP redeemable per call (of 2.15M supply). Registry is upgradeable proxy. Collateral FXRP/WFLR/sFLR priced via Flare oracles (FTSO)",
 dex_pools="CDP/USDT0 0.05% 0x975f0369d31f1dd79abf057ad369ae7d5b9f6fb4 $822k (on-chain pool balances: 501.9k USDT0 + 318.3k CDP); CDP/FXRP 0.3% 0xf42a78ae4d16fde28ef6be2899561954bf6d958c $74.4k; CDP/WFLR 0.3% 0x3596702a8bac8a8cff36f5c10a86db0e99f02984 $27.7k (DEX name not identified)",
 dex_depth_usd='~924k (GeckoTerminal reserve_in_usd sum, 4 pools; DexScreener returns none)',hypersync='yes (flare.hypersync.xyz)',
 tvl_or_supply_usd='supply 2.150M CDP; DefiLlama Enosys Loans TVL ~3.79M',status='candidate',
 notes="Found via DefiLlama protocol description 'Liquity V2 fork on Flare' + Blockscout search. A second CDP token 0x0d668BCeDa21d87b8e9105851111E3D04cfffB8a (registry 0xd1f313152abec8e8982ab86e9a493ba81e66aaeb, test RND/GTK collaterals, supply 38.1k, stored baseRate 100%) is a test deployment - ignore. Collateral FXRP/stXRP are XRP-wrappers so sell leg is on Flare DEXs")

MENTO_LIM="Single branch (collateral USDm 0x765de816845861e75a25fca122bb6898b8b1282a). Mento fork adds redeemCollateralRebalancing (callable only by liquidityStrategy 0x4e78bd9565341eabe99cdc024acb044d9bdcb985) and systemParams contract 0xc7829c5d1701ab366d248ca384c4caefd87ecdf1. getUnbackedPortionPriceAndRedeemability() reverts with 0xa407143a = FXMarketClosed() at query time (2026-11-14, Saturday) => redemption oracle unavailable while FX market closed; unbacked/redeemable amount ?"
MENTO_FEE="redemptionRate=min(100%, REDEMPTION_FEE_FLOOR(0.5%, systemParams) + baseRate'); DECAY_FACTOR=0.9885140204 (~60 min half-life, differs from BOLD's 6h), BETA=1; stored baseRate=100% (stale, lastFeeOp old) but getRedemptionRateWithDecay=0.5%. Verified from Blockscout source + systemParams getters"
MENTO_RC="CollateralRegistry (Mento v3 Liquity-v2 fork, verified Blockscout) "
R(network='celo',token='GBPm (Mento British Pound)',token_address='0xCCF663b1fF11028f0b19058d0f7B674004a40746',
 redeem_contract=MENTO_RC+'0x1bEDD4334335522B0a0e8e610d326B16B0a605Fb',redeem_function=FN,rate_formula=RF.replace('$1 of collateral','1 GBPm worth of USDm collateral (oracle FX rate)'),fee_type=FEE,fee_details=MENTO_FEE,
 limits=MENTO_LIM+". Branch debt 161,515.7 GBPm (upper bound of redeemable)",
 dex_pools="UniV3-style GBPm/USDT 0.01% 0xb1ea2e17c8abcfa5ba111c92a9a1ad8c5728153f $106k (GT). Mento's own AMM/FPMM pools not measured",dex_depth_usd='~106k (GT, one pool)',hypersync='yes (celo.hypersync.xyz)',
 tvl_or_supply_usd='supply 161,501.6 GBPm (USD value ? - FX rate not fetched); DefiLlama Mento V3 TVL ~4.3M (Monad+Celo)',status='candidate',
 notes="Mento v3 (DefiLlama 'Mento V3', Dexs) uses Liquity v2 CDPs for FX stables; token has no collateralRegistryAddress getter, registry found via Celo Blockscout name search 'CollateralRegistry'. Weak candidate: redemption only possible while FX oracle open; marginal depth; redeemable USD size unverified")
R(network='celo',token='JPYm (Mento Japanese Yen)',token_address='0xc45ecf20f3cd864b32d9794d6f76814ae8892e20',
 redeem_contract=MENTO_RC+'0x343815Db498D60a04ecf666F2FF9E5d6A2AC6d0E',redeem_function=FN,rate_formula=RF.replace('$1 of collateral','1 JPYm worth of USDm collateral (oracle FX rate)'),fee_type=FEE,fee_details=MENTO_FEE,
 limits=MENTO_LIM+". Branch debt 11,545,644 JPYm",dex_pools='UniV3-style cJPY/USDT 0.01% 0x04feae0d4a3d0051397ee09314dad768a37fb539 $112',dex_depth_usd='~112 (GT)',hypersync='yes (celo.hypersync.xyz)',
 tvl_or_supply_usd='supply 11,540,326.6 JPYm (USD value ?)',status='drop',notes='DEX depth ~$112 on GT; Monad JPYm 0x22f6A6752800eAB67b84748FeFc3cC658384aF72 is a separate token without CDP getters')
R(network='celo',token='CHFm (Mento Swiss Franc)',token_address='0xb55a79F398E759E43C95b979163f30eC87Ee131D',
 redeem_contract=MENTO_RC+'0x8530ee22A4AdC37B02d1Cd37fC120508663fEdf8',redeem_function=FN,rate_formula=RF.replace('$1 of collateral','1 CHFm worth of USDm collateral (oracle FX rate)'),fee_type=FEE,fee_details=MENTO_FEE,
 limits=MENTO_LIM+". Branch debt 52,151.1 CHFm",dex_pools='UniV3-style cCHF/USDT 0.01% 0x1aa2f83357150f811b1010c00020abe1462feb01 $109',dex_depth_usd='~109 (GT)',hypersync='yes (celo.hypersync.xyz)',
 tvl_or_supply_usd='supply 52,137.6 CHFm (USD value ?)',status='drop',notes='DEX depth ~$109 on GT. Other Mento tokens (EURm, ZARm, AUDm, CADm, KESm, ...) have no CollateralRegistry found in Celo Blockscout search (only 3 registries returned)')

R(network='sonic',token='ONE (Soneta)',token_address='0x8ed344e89527c6ce382fd1e23b4d6d4c2865b6a9',
 redeem_contract='CollateralRegistry 0x52851b9ebab7f11eaad4551166dcb40fa28b659a (token.collateralRegistryAddress() returns it; source not checked)',redeem_function=FN+' (assumed; selector not verified)',rate_formula=RF,fee_type=FEE,
 fee_details="getRedemptionRateWithDecay=0.5% (floor), stored baseRate 0.0000002 (lastFeeOp 1760187473); decay factor/BETA unverified (?)",
 limits="4 branches: wS (unbacked 13.7k, redeemable), WSTA-LBTC (debt 3.05k, getUnbacked reverts), wOS (0.28k, not redeemable), stS (0.35k, redeemable) => ~14k ONE redeemable",
 dex_pools="Balancer-v3-style waSonUSDC/ONE/BOLD 0.01% 0x60ad427d0864866e70b3e63a89bce689ce06db94 $26.5k; ONE/USDC.e 0x68397c12d20a02389177c12bb80b1f9aef5f6e7a $103",dex_depth_usd='~26.6k (GT)',hypersync='yes (sonic.hypersync.xyz)',
 tvl_or_supply_usd='supply 17,393.7 ONE',status='drop',notes="Replaces the earlier 'Soneta NOT FOUND' row in candidates.csv: Soneta stablecoin is ONE, found via Liquity forks list (forqty.com) + dexpaprika, confirmed on-chain. Depth <$50k and tiny redeemable size. Dedaub 'Sonata' audit mentioned in a search is probably the same project (unverified)")
R(network='saga',token='MUST (Mustang)',token_address='0xA8b56ce258a7f55327BdE886B0e947EE059ca434',
 redeem_contract='CollateralRegistry 0xf39bdcfb55374ddb0948a28af00b6474a566ac22 (source not checked)',redeem_function=FN+' (assumed)',rate_formula=RF,fee_type=FEE,
 fee_details="getRedemptionRateWithDecay=0.55% (floor looks 0.55%?), stored baseRate 25.6% stale (lastFeeOp 1768994768); decay/BETA unverified (?)",
 limits="8 branches (WETH,yETH,tBTC,wSAGA,wstATOM,KING,yUSD,SAVIOR); only branch 7 SAVIOR redeemable=1 (unbacked 155.3M MUST, oracle price 5.0 - looks fixed/illiquid collateral); other 7 branches redeemable=0 at query time",
 dex_pools='GT: MUST/USDC 0.3% 0xe79fb3015f6f6a4873c42dd614a6d8749388e467 $0.007; MUST/D, yETH/MUST $0',dex_depth_usd='~0 (GT)',hypersync='no (Saga not listed)',
 tvl_or_supply_usd='supply 154.39M MUST (~all SAVIOR-branch debt); DefiLlama marks stablecoin deadFrom 2026-02-16, no price',status='drop',notes='Liquity-listed friendly fork. Supply is inflated by SAVIOR branch; no DEX liquidity')
R(network='unichain',token='vyUSD (Vyro)',token_address='0x984Ae4C68FB3EC037FAC36d48622F30eB5AE1361',
 redeem_contract='CollateralRegistry 0xf281f8e111a4dc669ee02dd326bbb9251ec5d4d1 (source not checked)',redeem_function=FN+' (assumed)',rate_formula=RF,fee_type=FEE,
 fee_details="getRedemptionRateWithDecay=0.5% (floor), stored baseRate 100% stale (lastFeeOp 1773082637); decay/BETA unverified (?)",
 limits="3 branches WETH (unbacked 0), wstETH (5.52k), UNI (0.77k) => ~6.3k vyUSD redeemable",
 dex_pools='Uniswap v4/v3-style vyUSD/USDC 0.05% 0x8273f8aa0a528c776286195d53fb12cacc63006aebca40e012e2ec6203b3649b $11.7k',dex_depth_usd='~11.7k (GT)',hypersync='yes (unichain.hypersync.xyz)',
 tvl_or_supply_usd='supply 7,144.6 vyUSD',status='drop',notes='Found via Unichain Blockscout token search (forqty list: Vyro, vyUSD). Tiny')
R(network='katana',token='bvUSD (BitVault)',token_address='0x876aac7648d79f87245e73316eb2d100e75f3df1',
 redeem_contract='CollateralRegistry 0xd4869433152921a9c31d502f39972d6d5cabc179',redeem_function=FN+' (assumed)',rate_formula=RF,fee_type=FEE,
 fee_details="getRedemptionRateWithDecay=0.5% (floor); stored baseRate 100% stale (lastFeeOp 1749642439)",
 limits="1 branch (bvBTC) with branch debt 0 => nothing redeemable; supply is minted through other (whitelisted/stable-minting) paths",
 dex_pools='GT: bvUSD/vbUSDC 0.05% $11.9; AUSD/bvUSD $4.6; vbUSDT/bvUSD $0.1',dex_depth_usd='~17 (GT)',hypersync='yes (katana.hypersync.xyz)',
 tvl_or_supply_usd='supply 54,078 bvUSD',status='drop',notes='Found via GT search bvUSD (BitVault press release: friendly fork on Katana)')
R(network='plasma',token='ebUSD (Ebisu v2, Plasma)',token_address='0xef7b1a03e0897c33b63159e38d779e3970c0e2fc',
 redeem_contract='? token has no collateralRegistryAddress getter (bridged/OFT-style token); Ebisu Plasma registry not resolved',redeem_function='?',rate_formula='?',fee_type='?',fee_details='?',limits='?',
 dex_pools='GT: ebUSD/USDT0 $20; others <$2',dex_depth_usd='~22 (GT)',hypersync='yes (plasma.hypersync.xyz)',tvl_or_supply_usd='supply 448.1 ebUSD; DefiLlama Ebisu V2 TVL 0',status='drop',notes='Address from DefiLlama stablecoin 288 chainConfig')
R(network='ink',token='ATUSD / BOLD (test deployments)',token_address='0x48fb7cd602c6c7e852f2940cc1fab9995069f3b9 (+0xfa351c6ae3450d2aedf2b673a746b7e00d34bf65, 0x094d5baddfe298e20a73d0a73e54e21524e1bf1d, 0xcf24851f29751951b4b8abe87c6faff5322a4c2c, 0x43cd7ef4577423edd06c932ce289dbe5db7c7fb7, 0x06ab22ae0911aa4499745a5c791f1976a1fc7c19)',
 redeem_contract='6 CollateralRegistry: 0x130c961dcf9d89258119f8bB7344635616946BFF, 0x4E6E140e8a4237C955D7f3712F538Bc819e500e6, 0x4f27C0E0787569c70b7946FA7f19a40320fc53EF, 0x889837eA407B7F1d2ac669BCd5A74b1EFdb0449F, 0xc93eda5cb792635a329D53aD39d61BF6B2B53461, 0xe991Dc1a418080C82dFb3cA37C44eB863378a2b0',redeem_function=FN+' (assumed)',rate_formula=RF,fee_type=FEE,
 fee_details='floor 0.5%, stored baseRate 100%',limits='each has 1 WETH branch with 0 debt; token supply 0',dex_pools='none checked',dex_depth_usd='0',hypersync='yes (ink.hypersync.xyz)',tvl_or_supply_usd='supply 0',status='drop',notes='Real Liquity v2 code (getters answer) but empty test/staging deployments found via Ink Blockscout search; no known project')
R(network='scroll',token='unnamed (3 extra registries)',token_address='?',redeem_contract='CollateralRegistry 0x23a2d1CDEE9395E9f06dA3AA3d4a4CaA0d6f9e1f, 0x5eA9DC19ff592561CbA582217aC5cb276C930131, 0xb744A97E69B81397903B25E43fcf3f8a3b2CB09e',redeem_function='?',rate_formula='?',fee_type='?',fee_details='?',limits='totalCollaterals=0, boldToken=0x0 (uninitialised/impl contracts)',dex_pools='?',dex_depth_usd='0',hypersync='yes (scroll.hypersync.xyz)',tvl_or_supply_usd='0',status='drop',notes='Besides Quill (already in candidates.csv) Scroll Blockscout lists these registries; they are empty')
R(network='kaia',token='USDHN (Hann Finance)',token_address='?',redeem_contract='?',redeem_function='?',rate_formula='?',fee_type='?',fee_details='?',limits='?',dex_pools='?',dex_depth_usd='?',hypersync='no (Kaia not listed)',tvl_or_supply_usd='?',status='not_found',notes='Dedaub audit (2025-12-30) says Liquity v2 fork to launch on Kaia, mints USDHN; no address found, Kaia RPC not probed (outside requested list)')
R(network='starknet',token='USDU (Uncap Finance)',token_address='?',redeem_contract='?',redeem_function='?',rate_formula='?',fee_type='?',fee_details='?',limits='?',dex_pools='?',dex_depth_usd='?',hypersync='no (Starknet not listed)',tvl_or_supply_usd='DefiLlama TVL ~1.1k',status='drop',notes='Non-EVM (Cairo) Liquity v2 fork per forqty list; not probed on-chain; TVL ~$1.1k')

pre="DefiLlama stablecoin tokens on this chain probed with collateralRegistryAddress() (no hit)"
NF('berachain','yes (berachain.hypersync.xyz)',pre+"; DefiLlama CDP list (Beraborrow=v1/Prisma style, Roots); Liquity forks list (Beraborrow listed as v1 fork). No explorer name-search API available (berascan needs key). No true v2 fork found besides what candidates.csv has")
NF('avalanche','yes (avalanche.hypersync.xyz)',pre+"; DefiLlama CDP list (Teddy Cash, TopShelf, Defrost = v1 style). Only Aesyx (already in candidates.csv); Aesyx token listed by forqty as USXY - not rechecked. No explorer name-search available")
NF('swellchain','no (indexing halted)',pre+" (only Orki already known); no Blockscout name search available")
NF('linea','yes (linea.hypersync.xyz)',pre+"; forqty lists Linerum linUSD as 'Unscheduled'; web search found nothing; lineascan needs key")
NF('mantle','yes (mantle.hypersync.xyz)',pre+"; DefiLlama CDP: Aurelius (Ethos/v1 style); explorer.mantle.xyz returned 502")
NF('sei','yes (sei.hypersync.xyz; start block 79123881)',pre+"; forqty lists Vermillion as 'Unscheduled'; no address found")
NF('monad','yes (monad.hypersync.xyz)',pre+" (Mento JPYm/CHFm/GBPm on Monad are plain tokens without CDP getters; some probes got HTTP 429); no explorer name search")
NF('megaeth','yes (megaeth.hypersync.xyz)',pre+"; Blockscout name search (megaeth.blockscout.com) CollateralRegistry/BoldToken/TroveManager: empty")
NF('optimism','yes (optimism.hypersync.xyz)',"Blockscout name search: 2 'CollateralRegistry' contracts exist but are Unit-Protocol style (collateralsCount/vaultParameters, no totalCollaterals) - not Liquity v2; Ethos Reserve/HAI are v1/other. Only bridged BOLD (already in candidates.csv)")
NF('gnosis','yes (gnosis.hypersync.xyz)',pre+"; Liquity docs list a Gnosis fork as 'upcoming' only; Blockscout API blocked by Cloudflare")
NF('bsc','yes (bsc.hypersync.xyz)',pre+"; DefiLlama CDP on BSC are v1-style (Sable, Fluity, Satoshi) or other; Liquity docs list a BSC fork as upcoming only")
NF('polygon','yes (polygon.hypersync.xyz)',pre+"; DefiLlama CDP on Polygon are v1 style (PolyQuity, Defi Halal)")
NF('mode','yes (mode.hypersync.xyz)',"Blockscout name search: TroveManager/HintHelpers/CollSurplusPool exist (Ebisu v1, deprecated; v1-style) but no CollateralRegistry or BoldToken")
NF('taiko','no (Taiko not listed)',pre+"; no explorer API; nothing found in forks lists")
NF('flow','no (Flow EVM not listed)',"Blockscout (evm.flowscan.io) name search empty; no DefiLlama CDP; nothing in forks lists")
NF('hemi','no (Hemi not listed)',"Blockscout (explorer.hemi.xyz) name search empty; DefiLlama stables on Hemi (satUSD, USBD, VUSD) are not v2 (getter probe no hit); BIMA is Prisma-style")
NF('core','no (Core not listed)',pre+"; scan.coredao.org needs login; BIMA/BTCFi CDPs are other designs")
NF('rootstock','yes (rootstock.hypersync.xyz)',"Blockscout name search: only v1-style CollSurplusPool/HintHelpers (Sovryn Zero, Money Protocol); no CollateralRegistry/BoldToken")
NF('plume','yes (plume.hypersync.xyz)',"Blockscout: TroveManager + TroveManagerGetters only (v1-style), no CollateralRegistry/BoldToken")
NF('ronin','no (Ronin not listed)',"forqty lists Gyoza gyUSD as 'Unscheduled'; web search found nothing; no address")
NF('soneium','?',"Blockscout name search returned no CollateralRegistry contract (not in hypersync list checked)")
with open('/home/user/data/partial/liquity_v2_more.csv','w',newline='') as f:
    w=csv.DictWriter(f,COLS); w.writeheader(); w.writerows(rows)
print(len(rows),'rows')
