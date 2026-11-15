# Enosys Loans (Flare, Liquity v2 fork): redemption census, last 90 days

READ-ONLY research. No transactions sent. Code: `src/enosys/` (s1..s8, run in order). Raw data: `data/enosys/raw/*.parquet`. Tables: `data/enosys/redemptions.csv` (one row per tx), `data/enosys/redeemers.csv` (per EOA and per `tx.to` contract).

## Scope and completeness
- Window: head block 74,593,767 (ts 1794750141 = 2026-11-15 13:42 UTC) minus 90 d = ts 1786974141; first block with ts >= that is **67,613,908** (binary search on block timestamps). Range **67,613,908 .. 74,593,767** (6,979,860 blocks). First redemption in range: block 67,909,664 (2026-08-21); last: 74,368,401 (2026-11-12).
- Branches (CollateralRegistry `getTroveManager(i)`, i<4): FXRP 0xc46e7d05..8fb1, WFLR 0xb6cb0c53..c06d, stXRP 0x3866d5ea..3220, sFLR 0xb7997ecd..9303 (4 branches, not 3; stXRP exists).
- Event: TroveManager `Redemption(uint256 _attemptedBoldAmount, uint256 _actualBoldAmount, uint256 _ETHSent, uint256 _ETHFee, uint256 _price, uint256 _redemptionPrice)`, topic 0x84ec8e16..., signature confirmed from the verified implementation ABI on Flare Blockscout (impl 0xf0c94951..). Collateral amounts are in native token decimals (FXRP/stXRP 6, WFLR/sFLR 18); fee is paid in collateral.
- getLogs: ankr / public-rpc, 500k-block chunks x 4 branches = 56 chunk queries, **0 failed** (`raw/chunks_events.csv`). Receipts 8,928/8,928, prices 8,643/8,643 blocks, balances 12,870/12,870 batches, no failures.
- Independent cross-check: CollateralRegistry emits one event per `redeemCollateral` call (topic 0xc454ee9b); over the same range it gives 8,992 calls in 8,928 distinct tx, and the tx set equals the TroveManager-event tx set exactly (no tx missing either way). Receipt logs contain exactly 26,135 `Redemption` logs = the 26,135 events collected.

## Totals
| | |
|---|---|
| Redemption txs | 8,928 (all status=1); branch events 26,135 (FXRP 8,992, sFLR 7,948, stXRP 6,347, WFLR 2,848) |
| CDP redeemed | 2,392,046 (FXRP 2,019,737; sFLR 294,062; stXRP 59,310; WFLR 18,939) |
| Collateral out | $2,367,600 at the protocol's own oracle price in the event |
| Redemption fee (paid in collateral to troves) | $24,447 (about 1.0% average) |
| Atomic (tx has DEX Swap events) | 8,876 txs, 2,303,904 CDP |
| Plain holder redemption (no Swap) | 52 txs, 88,142 CDP, 2 EOAs (0x6d9807..: 48 txs; 0x6e3e32..: 4) |
| Gas | 52,057 FLR = $332 (avg 5.8 FLR per tx; gasUsed 1.2M..12.6M, avg 4.6M) |

Pattern of an atomic tx (checked on tx 0x3d7746bc..): bot flash-swaps CDP out of the CDP/USDT0 V3 pool 0x975f0369.., calls `redeemCollateral`, gets FXRP/stXRP/sFLR, sells them through V3/V2 pools into USDT0, repays the pool in USDT0. Typical profit per tx is cents.

## Method
- **FLR / XRP price**: FTSOv2 `getFeedById(bytes21)` on `FtsoV2` 0x7bde3df0.. (address from FlareContractRegistry), archive `eth_call` at the redemption block. Feed ids FLR/USD 0x01464c52.., XRP/USD 0x01585250... Cross-check: price in the Redemption event vs my FTSO-derived price differs by at most 0.15% on every event (mean ~0%).
- sFLR = FLR price x `sFLR.getPooledFlrByShares(1e18)` at block; stXRP = XRP price x `stXRP.convertToAssets(1e18)/1e18` at block; FXRP = XRP price; CDP, USDT0, USDC.e = $1 (assumed, no depeg check). Other tokens seen in logs (HLN, USDT, eUSDT, WETH, APS, SPRK, cysFLR) net to exactly zero in every tx, so they are not valued.
- Account set per tx = {tx.from, tx.to}; internal moves cancel.
- **(a) token-flow**: net ERC20 Transfer delta of the account set per tx, valued at block prices, minus gas (gas = gasUsed x effectiveGasPrice, valued at FTSO FLR price). Native FLR moves are not visible in logs (WNat emits no Deposit/Withdrawal), so (a) misses native inflows other than via the balance check.
- **(b) balance**: `balanceOf` / `eth_getBalance` at block N-1 and N for both accounts and every priced token they touched in the tx (+ native FLR). Native delta of the EOA already contains gas, so "net" is directly comparable with (a)-net. Where several of our txs share an (account, block), the block delta is booked once on the lowest-txindex tx (others NaN, "bal_shared_block"; 50 txs); totals stay exact. 7,264 txs are not first in their block (txindex>0), 108 txs sit in a block where the same account has another redemption tx; unrelated txs from the same account in the same block would also leak in (not observable here). 44 balance rows for tokens untouched by our tx had no N-2 baseline and were dropped.
- Agreement: per tx |flow_net - bal_net| mean $0.006, p99 $0.012 (excluding shared-block txs).
- Bug fixed during the work: int64 overflow in gas = gasUsed x price (gas first came out negative); recomputed in float.

## PnL (90 days, USD, net of gas)
| | token-flow (a) | balance (b) |
|---|---|---|
| All 8,928 txs | **+880.5** (gross 1,212.7, gas 332.3) | **+877.3** (gross 1,207.4) |
| Atomic only (8,876) | +1,761.6 | +1,758.5 |
| Plain holders (52) | -881.1 | -881.1 (fee paid by exiting holders, not arbitrage) |

Atomic txs: win rate 86%, median +$0.027/tx, mean +$0.20/tx, about +7.6 bp of CDP volume net. Biggest single tx +$237 (0xfa422066.., EOA 0xede234.., 6,940 CDP).

Trend (all txs, flow net by week): Aug 17-23 +418 (12 txs), Sep 14-20 +391 (2,081 txs), Sep 21-27 -52, Oct 19-25 +128, Oct 26-Nov 1 -25, Nov 2-8 -164, Nov 9-15 -45. Last 30 days: all txs -23 (atomic only +506); last 14 days: all -250 (atomic only +112). Profit is thin and falling; competition is visible (37 EOAs, 30 contracts).

## Groups (full table in `redeemers.csv`; share = address net PnL clipped at 0 / sum of clipped nets over addresses)
EOA (flow net, balance net, share by flow):
| EOA | txs | CDP vol | flow net | bal net | share |
|---|---|---|---|---|---|
| 0xb8e6878a..6f | 2,530 | 570,558 | 531.6 | 504.3 | 27.6% |
| 0xede23489..e2 | 214 | 50,652 | 403.7 | 403.1 | 20.9% |
| 0x5f78b116..ed | 2,917 | 691,984 | 228.2 | 220.1 | 11.8% |
| 0x337849a9..c7 | 1,436 | 247,640 | 163.6 | 148.0 | 8.5% |
| 0xfcda2bc7..f8 | 78 | 80,788 | 123.5 | 119.3 | 6.4% |

Contract (tx.to): 0xe27a60f6.. 2,452 txs +511.6 (26.6%); 0xb7f9ee9a.. 176 txs +401.2 (20.8%); 0xde116cef.. 2,902 txs +227.1 (11.8%); 0xfb26fb53.. 1,436 txs +163.6 (8.5%); 0x3459a306.. 227 txs +137.6 (7.1%).
Top-1 share: EOA 27.6% (flow; 28.6% balance), contract 26.6%; top-3 EOA 64%, top-3 contracts 63% (variant with positive-tx sums: 27.5%). Excluding plain holders the shares are essentially the same (28.6% / 27.6%).

## Stop rule
- Total net PnL: +$880 (a) / +$877 (b), both >= $150 (also if only atomic: +$1,762).
- Max single-address share of positive profit: 27.6% EOA / 26.6% contract, both < 80%.
- Verdict: **not "close"** by the stop rule; per the instruction only the numbers are reported, step 1 not started.
- Caveats for interpretation (not part of the rule): total is ~0.04% of redeemed CDP (bot margin cents per tx), concentrated in a few large outliers, and negative over the last ~3 weeks once plain holders are included; USDT0/USDC.e taken at $1; gas priced at FTSO FLR; reported PnL excludes any cost of capital, failed/reverted attempts (only successful txs are visible in event logs) and the bots' own pool fees beyond what shows in transfers (included implicitly).

## Шаг 1: episodes (same 90-day window, blocks 67,613,908..74,593,767)
READ-ONLY, no transactions. Code `src/enosys/` s9..s17 (+ `quoter.py`, `rpcbatch.py`); tables `data/enosys/episodes.csv` (primary, size <= 10,000 CDP), `episodes_uncapped.csv`, `top10_check.csv`, `pools_used.csv`, `exit_pools.csv`, `validation_branch_model.csv`, `step1_summary.json`, `step1_match.json`; raw in `raw/`.

**1. Pools (s9, s11).** Swap events in the 8,928 redemption receipts: CDP is bought in 3 Enosys V3 pools: CDP/USDT0 fee 500 `0x975f0369..` (3,987 swaps, ~45% of atomic txs; 183k CDP + 557k USDT0), CDP/FXRP 3000 `0xf42a78ae..` (3,384; 13k CDP), WFLR/CDP 3000 `0x3596702a..` (1,525; 5k CDP). Factory `getPool` shows no other CDP pool with liquidity. Exit pools (TVL by balances): FXRP->USDT0 1000 `0x927485..` $1.7M, 3000 `0x686f53..`, 500 `0x88d467..`; WFLR->USDT0 1000 `0x192283..` $1.5M, 3000 `0x3c2a7b..`; sFLR->WFLR 100 `0x019b44..`/`0xc9baba..`, 500 `0x25b4f3..`; stXRP->FXRP 100 `0x2a91d9..` $5.3M, 500 `0xa4ce7d..`; WFLR->FXRP 3000 `0x9f6c46..`/`0xb4cb11..`. (Full list with V2 pools in `exit_pools.csv`.) V2 pools (<= $230k) and the secondary CDP pools are NOT used as legs in the confirmation (disclosed simplification: slightly understates profit).
**2. Screen (s10, s12-s14).** getLogs Swap events: CDP pools 116,106 events, exit pools 1.76M events (0 failed chunks); CR `BaseRateUpdated/LastFeeOpTimeUpdated` 13,002 events. 62,888 evaluated blocks = every block with a swap in a CDP pool or a redemption (state at END of block). Marginal margin per CDP = (1-rate)*sum_i w_i*E_i/p_i - px/(1-0.0005) (px from sqrtPriceX96; rate = 0.5% + decayed baseRate; w_i unbacked shares and redeemability from `getUnbackedPortionPriceAndRedeemability` grid every 3000 blocks; p_i FTSO grid every 200 blocks; E_i spot*(1-fee) of exit pools). Margin at size 0 is an upper bound for any size; candidates = margin > -0.02% -> **9,232 blocks** (CDP price is pinned at 0.9895-0.9958, median 0.995, i.e. at the 0.5% floor, so half of blocks are borderline).
**3. Confirmation (s15).** eth_call at block B, nothing sent: (a) TM `getUnbackedPortionPriceAndRedeemability` x4 (unbacked, protocol price, redeemable = TCR>=SCR and no shutdown), split x*unbacked_i/total (x capped at total unbacked); (b) `getRedemptionRateForRedeemedAmount(x)` at B; (c) collateral = amount*10^dec/price*(1-rate); (d) buy x CDP = exact-out swap on the real pool code; (e) sell via best-spot route per collateral, real pool swaps chained. Swap quotes are produced by `eth_call` of `pool.swap` with a 12-byte callback contract injected by state override (reverts with the deltas); checked bit-exact against 12 real Swap events (amount0/amount1 equal). Branch model (split, price, fee) checked on 120 real redemption txs at block-1: collateral out error median ~0, p99 6.5e-6, max 1.3e-4 relative; CDP split error <= 8e-5 CDP (`validation_branch_model.csv`). Stage A: sizes 50 and 400 CDP -> 1,810 blocks with gross profit > est. gas; stage B: 8 coarse sizes (30..4000) + 4 refinements, plus edge extension up to 5x past the grid when the optimum sat at the top (111+35 blocks): 14-26 evaluations per block. Gas = median gasUsed of atomic redemption tx 4,136,305 x (baseFee at block + median priority 150 gwei) x FTSO FLR ~ $0.02 per tx. **Flash loan: none external.** The bots flash-swap CDP out of the CDP/USDT0 V3 pool itself (checked in tx 0x3d7746bc..) and pay in USDT0 in the callback; fee = the 0.05% pool fee already inside the buy quote, extra fee 0. No Aave-style lender was looked for; if V3 `flash()` were used instead the cost would be the pool fee tier (>= 0.05%) on the borrowed USDT0.
**4. Result (episode = consecutive profitable evaluated blocks, gap <= 300 blocks; profit = max over blocks).** Primary (size <= 10,000 CDP, max real redemption was 9,483): **800 episodes in 90 days = 267/month, $1,336 total = $445/month**, 1,878 profitable blocks (63% of episodes last one block). Median $0.14; quantiles p10 $0.02, p25 $0.05, p75 $0.40, p90 $1.36, p95 $3.63, p99 $22.9, max $537. Per 30-day bucket: $1,128 / $134 / $74 (347 / 254 / 199 episodes), calendar Aug 878, Sep 335, Oct 102, Nov 21. Without the size cap: $3,728 total = $1,243/month (one episode, #22, $2,888 at 98k CDP, is 77%): not used because trove capacity per branch and a single exit route are not verified at that size. Top-10 (capped): $537, $92, $46, $36, $29, $26, $24, $23, $23, $19 (`episodes.csv`, `top10_check.csv`).
**Phantom check of top-10 (neighbouring real swaps/receipts).** 9 of 10 episodes are ended by a real redemption tx inside [start, end+1] with real CDP pool buys (e.g. #22: 14 buys, 40.9k CDP, 4 tx, real net $379 vs model $537; real best tx margin 3.4% at 6,940 CDP vs model 6.3% at 8,485: FTSO XRP was falling ~12% in 800 blocks while FXRP pools lagged, so the opportunity is real but the model overstates by ~1.3-1.9x on 8 of 10 episodes, equal or lower on 2). #18 ($92, unclaimed) has 3 ordinary swaps, no redemption, price unchanged (0.99572) and next state margin +0.07%: not confirmed by any real transaction, treat as unverified.
**5. Match with step 2.** A redemption tx in block b in [start, end+1] counts as capture. Captured: **559/800 = 70% of episodes, 82% of capped episode profit**; delay from episode start: median 0 blocks, p90 3; same/next block 484 episodes (60.5%, 55% of profit); real net flow of tx inside windows $1,291 vs model $1,094. First reactors: EOA 0xb8e6878a 44% and 0x5f78b116 34% of same/next-block reactions by count (top-2 = 78%); by profit 0xfcda2bc7 73% + 0xb8e6878a 15% (= 89%, driven by episode #22). Unclaimed 241 episodes, $242 total (median $0.16, 76% single-block, 89% < $1, best size median 400 CDP, gross median $0.18 vs gas $0.02): too thin or too short to be seen; the median time to the next redemption after the end is 368 blocks, only 32% within 30 blocks. Only 13% of the 8,928 redemption tx fall inside an episode window (7,674 atomic tx are outside): the bots mostly work on in-block dislocations (swap and redemption in the same block), which end-of-block states cannot show; this is a limit of the method, not captured profit.
**Trend (step-2 net of tx).** Flow net by calendar month: all tx Aug +451 (79 tx), Sep +441, Oct +268, **Nov -279** (1,554 tx; the 52 plain holders pay the fee); atomic only Aug +451, Sep +782, Oct +446, Nov +83. Episode profit fell from $1,128 (first 30 d) to $134 and $74 (last 30 d; last 60 d average $104/month).
**Verdict vs criteria: close.** (1) net < $500/month: primary $445/month (uncapped upper bound $1,243), and only $74-134/month in the last two 30-day buckets; (2) 1-2 addresses >= 80% reacting same/next block: 78% by count, 89% by profit (borderline, supports closing). Caveats: end-of-block states only, V2 pools and secondary CDP pools not used as legs, USDT0 = $1, FTSO/market basis causes the few large episodes, no cost of capital, failed attempts invisible, redeemable troves per branch not checked (hence the 10k cap), screen margin slack -0.02% (blocks below it not quoted; the validation of a margin upper bound relies on grids for FTSO/TM shares between samples).
