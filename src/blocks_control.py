"""Replay the dense ADMM baseline on precisely the new reduced-solve test states."""
from native import *
def matched():
    old=pd.read_csv(res/'blocks.csv.gz').query('mode==0 and fold==0')
    rows=[]
    for n in [32,64,128]:
        for seed in [342751,680123]:
            ids=write('air',n,seed=seed,B=1024)
            subprocess.run([src.parent/'native'/'core',res/'input.bin',res/'comparison.csv'],check=True)
            a=pd.read_csv(res/'comparison.csv');a['N']=n;a['seed']=seed;a['query']=ids[a['index']]
            base=old.query('N==@n and seed==@seed')
            assert np.array_equal(base['query'],ids) and np.array_equal(base.reference.values[a['index'].values],a.code)
            rows.append(a)
    out=pd.concat(rows)
    out.to_csv(res/'matched.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    u=out.query('mode==2 and fold==0')
    print(u.groupby(['N',u.stateactive>0]).step.agg([len,lambda a:sum(a>0)]))
    for k in ['input.bin','comparison.csv']:(res/k).unlink()
if __name__=='__main__':matched()
