"""Fresh block test. Only call Python outside the timing loop."""
from native import *
def trial(name):
    rows=[]
    for n in [32,64,128]:
        for seed in [342751,680123]:
            ids=write('air',n,seed=seed,B=1024)
            assert len(ids)==1024
            subprocess.run([src.parent/'native'/'blocks',res/'input.bin',res/'out.csv',res/'lift.bin'],check=True)
            a=pd.read_csv(res/'out.csv');a['N']=n;a['seed']=seed;a['query']=ids[a['index']]
            assert (a.raw!=-999).all() and (a.query('mode!=1').code==a.query('mode!=1').reference).all()
            assert a.query('mode==2').groupby('index').step.nunique().max()==1
            X=np.fromfile(res/'lift.bin',dtype='d').reshape(len(ids),6,n)
            if name=='blocks':
                np.savez_compressed(res/f'block_{n}_{seed}.npz',X=X)
            else:
                assert np.array_equal(X,np.load(res/f'block_{n}_{seed}.npz')['X'])
            print(a.groupby('mode').agg(dict(ns='median',step='mean',iterations='median')),flush=True)
            rows.append(a)
    pd.concat(rows).to_csv(res/(name+'.csv.gz'),compression={'method':'gzip','mtime':0},index=False)
    for k in ['input.bin','out.csv','lift.bin']:(res/k).unlink()
if __name__=='__main__':
    for name in ['blocks','blocks_repeat']:trial(name)
