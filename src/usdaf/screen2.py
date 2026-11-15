"""Step 1.1b: tighter (still optimistic) screen. Upper bound of max profit per segment, ignoring buy slippage:
 profit(x) <= x*(U*(1-r0-x/S) - p) - gas_lb  ->  max = S*(U*(1-r0)-p)^2/(4U) - gas_lb
 U = weighted unwind factor from ugrid (6h grid, nearest) + 0.10% slack; p = best small-size ask; r0 = decayed rate at segment end;
 gas_lb = 100% of modelled gas (baseFee+0.05 gwei prio, 2.8M gas). Writes candidate2 into segments.parquet."""
import numpy as np, pandas as pd
S = pd.read_parquet('/home/user/data/usdaf/raw/segments.parquet')
G = pd.read_parquet('/home/user/data/usdaf/raw/ugrid.parquet').dropna(subset=['U_f']).sort_values('block')
idx = np.searchsorted(G.block.values, S.seg_end.values, side='right') - 1; idx = np.clip(idx, 0, len(G) - 1)
g = G.iloc[idx].reset_index(drop=True)
U = g.U_f.values + 0.001; m = U * (1 - S.rate_dec_end.values) - S.best_px.values
S['U_f'] = g.U_f.values; S['margin'] = m
S['ub_profit'] = np.where(m > 0, g.S.values * m**2 / (4 * U), 0) - 1.0 * g.gas_usd.values
S['candidate2'] = S.ub_profit > 0
S.to_parquet('/home/user/data/usdaf/raw/segments.parquet')
print(len(S), 'segments; candidate2', S.candidate2.sum(), 'blocks', (S[S.candidate2].seg_end - S[S.candidate2].seg_start + 1).sum())
print(S.ub_profit.describe())
