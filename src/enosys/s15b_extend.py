"""Step-1 / 4b: size optimum at the edge of the coarse grid (best x >= 4000 CDP) -> extend the grid upward (8k..64k) and refine; parts X_*.parquet.
Repeats until the best size is interior (max 3 passes)."""
import sys,glob,os,time;sys.path.insert(0,'/home/user/arbnominal/src/enosys')
from s15_confirm import *
S=pd.read_parquet(R+'screen.parquet').set_index('block')
def load():
    fs=[pd.read_parquet(f) for f in glob.glob(P+'*_*.parquet')];fs=[f for f in fs if len(f)]
    return pd.concat([f[['block','x','ok','profit_gross']] for f in fs])
for it in range(3):
    E=load();E=E[E.ok]
    b=E.sort_values('profit_gross').groupby('block').last()
    gmax=E.groupby('block').x.max()
    todo=b[(b.profit_gross>0.1)&(b.x>=gmax[b.index]*0.999)&(b.x<2e5)].index  # best at top edge of evaluated sizes
    print("pass",it,"blocks at upper edge",len(todo),flush=True)
    if len(todo)==0: break
    tm=tm_data([int(x) for x in todo]);items=[]
    for blk in todo:
        r=S.loc[blk];r=r.copy();r['block']=blk;top=gmax[blk]
        for m in (1.5,2.25,3.4,5.1): items.append(dict(block=int(blk),x=float(top*m),plan=plan_of(r),tm=tm[int(blk)]))
    out=evaluate(items)
    pd.DataFrame(out).to_parquet(f"{P}X_{it}.parquet")
