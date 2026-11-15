# USDaf (Asymmetry, Ethereum) — redemption-arbitrage study

Period: blocks 25,769,792 → 26,415,389 (2026-08-16 → 2026-11-14, 90.0 days). Read-only; everything from historical `eth_call`/logs/receipts/traces.
Code: `/home/user/src/usdaf/` · raw cache: `/home/user/data/usdaf/raw/` · tables: `/home/user/data/usdaf/{episodes,redemptions,redeemers}.csv` · latest-block dump: `/home/user/data/usdaf/diag_latest.txt`.

## 0. Contracts verified
- CollateralRegistry 0x33d6…60fe (Sourcify) and TroveManager 0xf8a2…1718 (Blockscout) are **byte-for-byte identical** to the BOLD sources in `src/census/` (CR, TM, Constants). Fee = min(100%, 0.5% + baseRate·0.998076^min + x/supply); redemption split pro-rata to redeemable branches' unbacked debt; per-call cap = total unbacked; troves with ICR<100% skipped; no minimum amount.
- USDaf-specific part is the price feeds (verified on Blockscout, `src/PriceFeeds/USDaf/*`): stable branches use `WETHPriceFeed` wrapping an ERC-4626 oracle = Chainlink(underlying/USD) × `convertToAssets` (sUSDS: USDS/USD; sfrxUSD: frxUSD/USD; scrvUSD: crvUSD/USD). **st-yBOLD (ysyBOLD) oracle = yBOLD.convertToAssets(stYBOLD.convertToAssets(1)) with no market price — BOLD is assumed = $1.** BTC branches: redemption price ≠ normal price (tBTC: 65,511 vs 65,040 at latest block).

## 1. Task A — why USDaf sits ~1.1% below peg while the fee floor is 0.5%

State at block 26,415,389 (2026-11-14 19:43 UTC): supply 186,796 USDaf; baseRate 0.140% decayed to 0.0137% (last redemption 20.1 h ago); baseFee 0.14 gwei; ETH $1,832.

| branch | debt | SP | unbacked | share | TCR | SCR | status |
|---|---|---|---|---|---|---|---|
| ysyBOLD (st-yBOLD) | 132,963 | 19,033 | 113,930 | 71.8% | 1.28 | 1.05 | redeemable, 8 active troves |
| sUSDS | 19,960 | 1,201 | 18,759 | 11.8% | 1.29 | 1.05 | 1 trove |
| sfrxUSD | 19,935 | 1,011 | 18,924 | 11.9% | 1.46 | 1.05 | 1 trove |
| tBTC | 13,945 | 6,805 | 7,140 | 4.5% | 2.51 | 1.10 | 1 trove |
| scrvUSD, WBTC18 | ~0 | — | 0 | 0 | — | — | fully redeemed out |

No shutdown, all TCR ≫ SCR, `lastZombieTroveId = 0` everywhere; 9 zombie troves all have **0 debt** (left-over collateral only, e.g. 40.3k scrvUSD) → no zombie/unredeemable issue. Total unbacked 158.8k (cap per call, never binding at realistic sizes).

**Where the 1.1% goes (x ≈ 260 USDaf, the optimum):**
| item | value |
|---|---|
| Buy price, real quotes (best: Curve fxUSD/USDC/USDaf/BOLD; v4 USDaf/USDT, Curve USDaf/frxUSD, USDaf/scrvUSD within 0.1%) | 0.98904 $/USDaf at $25, 0.9898 at $300, 0.9916 at $1.2k, 0.9935 at $2.5k (GT's 0.988 is a mid/last-trade, not executable) |
| Redemption fee `getRedemptionRateForRedeemedAmount` (contract = analytic) | 0.514% at x→0, **+0.0535% per 100 USDaf** (BETA=1, tiny supply): 0.65% @260, 1.05% @1k, 1.58% @2k, 5.87% @10k |
| Unwind vs oracle (real quotes, same block) | st-yBOLD → yBOLD → BOLD (instant ERC-4626 redeems; yBOLD pulls BOLD out of the Liquity WETH SP) → USDC on Curve BOLD/USDC: **−0.337%** (BOLD bid 0.9966); sUSDS → USDS → LitePSM (tout 0): +0.01%; sfrxUSD → Curve → frxUSD → USDT: +0.07%; tBTC → Curve WBTC → v3 USDT: +0.17%. Weighted ≈ **−0.23%** |
| Gas | 2.8M gas (median of bot txs) × (0.141 + 0.05 prio) gwei × $1,832 = **$0.98** |
| Result | value 257.74 − cost 257.26 = **+$0.48 gross, −$0.50 net** (direct re-quote: −$0.50). Positive gross only for x ≈ 50–550; even with 0 priority fee gas is $0.72 → net −$0.24 |

Diagnosis: the discount is the **equilibrium arbitrage floor**, not a mispricing. Price ≈ 1 − [0.5% floor + decayed baseRate + x/supply + ~0.23% unwind (mostly BOLD trading 0.3% under peg, inherited via 72% st-yBOLD collateral) + gas/x]. Because supply is only 187k, every $100 redeemed adds 0.054% to the fee, so profitable size is capped at a few hundred USDaf and profit at cents–dollars. Arbs do run: 307 redemptions in 90 d (95.0k USDaf ≈ half the supply), median 279 USDaf, median rate 0.95%; each pushes baseRate +~0.15% with a 6 h half-life, so the floor ratchets up while holders keep exiting. Flash loans are free (Morpho seen in bot txs), the wrappers are instantly redeemable — the binding costs are the fee slope, BOLD's discount and gas.
**Now: no atomic profit at any size (best −$0.50; −$0.24 even with zero priority fee; +$0.48 before gas).**

## 2. Step 1 — episodes (90 d)
Method: piecewise-constant buy price after every event of the 4 buy venues (Curve get_dy / v4 sqrtPrice at block) × analytic baseRate decay from CR events → 2,417 segments. Optimistic screen (6-h grid of real unwind factors +0.10% slack, no buy slippage, full gas) left 671 segments; each confirmed with the full model at its last block (most-decayed fee): buy curves on 4 venues with greedy split, fee from baseRate/supply (checked vs contract at the optimum), collateral per TM formula, real unwind quotes, gas = 2.8M × (baseFee + 0.05 gwei), golden-section over x ∈ [10, 2500]. Episode = consecutive profitable segments, profit = max.

- **27 episodes = 9.1 / month; total $21.07 = $7.1 / month; median $0.26.**
- Quantiles: p10 $0.02, p25 $0.10, p50 $0.26, p75 $0.85, p90 $2.06, max $5.17.
- Sensitivity, priority fee 0 (what bots pay): 191 episodes, $53 total = **$18 / month**, median $0.15 (only already-confirmed segments re-scored → lower bound on count).
- Largest dislocation (2026-10-29, USDaf 0.95 in Curve USDaf/scrvUSD) was **not** profitable: gross ≤ $88 at x ≈ 3.4k, but baseFee was 36–219 gwei → gas $226–1,389. 3 segments hit the x=2500 grid cap — all in that gas spike, re-run up to 10k: still −$125 … −$1,301.

Top-10 (verification: model vs direct re-quote at the same block; neighbour events/receipts):
| date (UTC) | start block | profit $ | x | direct $ | captured / delay | realised by capturer (gross flows / pnl balance) |
|---|---|---|---|---|---|---|
| 10-28 22:53 | 26294346 | 5.17 | 1112 | 5.18 | yes, +1 blk, 0xa0f1… | 4.27 / 0.92 (paid $3.04 to coinbase) |
| 08-22 15:48 | 25811683 | 3.69 | 1155 | 3.70 | yes, +1, 0x4659… | 7702-style self-call: flows n/a / 1.19 |
| 09-06 00:37 | 25914763 | 2.53 | 810 | 2.53 | yes, +1, 0x7966… | 2.52 / −0.34 |
| 08-26 12:09 | 25839295 | 1.75 | 800 | 1.75 | yes, +1, 0x492d… | n/a / 1.25 |
| 08-28 12:50 | 25853849 | 1.57 | 810 | 1.57 | yes, +1, 0x7966… | 1.92 / −0.85 |
| 08-26 12:37 | 25839433 | 0.98 | 730 | 0.98 | yes, +2, 0x492d… | n/a / 1.05 |
| 08-19 23:14 | 25792372 | 0.90 | 650 | 0.91 | no (closed by a Curve 4pool trade) | — |
| 11-14 14:02 | 26413695 | 0.79 | 507 | 0.79 | no (1 block) | — |
| 10-18 13:14 | 26219679 | 0.55 | 508 | 0.56 | yes, +1, 0xa0f1… | 1.58 / 0.94 |
| 10-29 20:37 | 26300838 | 0.53 | 1114 | 0.54 | no (gas spike period) | — |
All top-10 re-quote within $0.01; the captured ones were redeemed in the next block with realised gross of the same order → **real, not phantoms**. Most top episodes are 1–2-block states created by a large USDaf sell and back-run in the next block.

## 3. Step 2 — who redeems (307 txs, all status 1)
- 303 atomic (USDaf bought on a DEX inside the tx), 4 plain holder redemptions direct to CR (0xb2b7…, 0x5bb5…; 524 USDaf).
- Bot contracts (share of txs): 0x7966…ee94 "c0ffee*" (22 EOAs) 28.7%; 0x84f0…a5c3 25.7%; 0x0000…0cac 20.2%; 0xa0f1…75ea 12.7%; ~12 small ones 12.7%. No address holds ≥80% of txs or profit (gross-flow shares 29% / 25% / 21% / 20%).
- PnL over 90 d, all redeemers: gross token flows **+$160**, gas $128, coinbase transfers (trace_transaction, drpc) $26 → **(a) flows net +$6.2; (b) balance diff −$12.7**; per tx median (a) $0.024, (b) $0.023. Method gap is explained by address scope: c0ffee bots forward profit outside {EOA, contract} (balance shows −gas), EIP-7702 self-call bots keep ETH natively (flows miss it). Either way ≈ $0 net.
- Capture of step-1 episodes: 17/27 (63%), **84% of episode profit**; delay median 2 blocks, top episodes +1 block. Uncaptured 10 episodes total $3.40 (mostly < $0.30, one 0.79 single-block, one closed by another trader).
- Of 203 redemptions whose previous block was evaluated, only 23 show model profit > 0 at the previous block's end (median −$0.18): bots back-run inside the same block / pay 0 priority, i.e. they work at the margin of our 0.05-gwei cost assumption.

## 4. Verdict
Stop criteria: < ~$500/month net → **met by two orders of magnitude** ($7/month modelled, $18/month at 0 priority fee, ~$0 actually realised by the incumbents; gross extracted by everyone $54/month). Competition also reacts in the next block. **Close USDaf.** The structural reason is permanent while supply stays ~$190k: the BETA=1 fee slope (0.054%/100 USDaf) caps size at hundreds of dollars.

## 5. Caveats / unknowns
- Episode starts inside a segment are analytic (only fee decay varies); `profit_start` at the start block is sometimes negative (oracle/BOLD drift) → start blocks and delays are approximate. Episode profit uses the end-of-block state; intra-block back-run opportunities (after a victim swap, same block) are not modelled — likely why bots redeem when our end-of-block model reads slightly negative.
- Gas = fixed 2.8M units (median of bot txs); a leaner contract would lower this — see the 0-priority sensitivity.
- Buy venues: 4 pools (Balancer v3 BOLD/USDaf/waUSDT/waUSDC had 0 swaps in the period, UniV4 BOLD/USDaf gave no quote, not used). USDC = USDT = $1. LitePSM liquidity for USDS→USDC assumed sufficient (tout = 0 read on chain).
- Segments rejected by the optimistic screen were not re-evaluated at 0 priority fee → $18/month is a lower bound for that scenario; the hard ceiling is the $160 gross that all redeemers actually realised in 90 d.
- 9 txs priced with an unknown token in one method (see `unknown_tokens` column); impact is cents.
