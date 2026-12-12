from pathlib import Path
import numpy as np,pandas as pd
res=Path(__file__).resolve().parents[1]/'results'
def process(name):
    a=pd.read_csv(res/(name+'.csv.gz'));a.ns/=1.e3
    x=a[(a['mode']==2)&(a.fold==0)].copy()
    x['wrong']=x.raw!=x.reference;x['far']=(x.plan_diff>1e-4)&(x.step==1)
    x['active']=x.stateactive>0;x['gain']=x.step*(1-x.normal);x['lost']=x.normal*(1-x.step)
    print(x.groupby(['N','active'])[['step','wrong','equal','normal','gap','far','gain','lost']].sum())
    print(x.groupby(['N'])[['step','wrong','equal','normal','gap','far','gain','lost']].sum())
    print(a.groupby(['N','mode']).ns.agg(['mean','median',lambda x:np.percentile(x,99),'max']).round(3))
    print(x.groupby(['N','seed']).step.sum())
    rng=np.random.default_rng(607399);out=[]
    for n,d in a.groupby('N'):
        u=d.pivot_table(index=['seed','index'],columns='mode',values='ns',aggfunc='median')
        z=u[2].values-u[0].values
        s=np.median(z[rng.integers(0,len(z),(3000,len(z)))],axis=1)
        out.append([n,np.median(z),*np.percentile(s,[2.5,97.5]),np.mean(z<0)])
    out=pd.DataFrame(out,columns=['N','median_change','lower','upper','fraction_faster']);print(out)
    out.to_csv(res/(name+'_paired.csv'),index=False)
if __name__=='__main__':
    for name in ['blocks','blocks_repeat']:process(name)
