"""Reconstruct the first stop or final abstention for every constrained held-out 4-bit case."""
from learn import *
def log(k):
    m=7;M=conf(k);p=M['m'];L=np.load(res/(k+'_fit.npz'))
    data=np.load(res/(k+'_hold.npz'));f=data['f'];v0=-f@M['U']
    ix=np.flatnonzero(abs(v0).max(1)>1);f=f[ix];a=v0[ix].clip(-1,1);t=a+(v0[ix]-a)@(L['C']*L['scale'])
    rows=[];seen=np.zeros(len(f),bool);W=M['W']
    for it,z,y,_ in trajectory(M,f,t):
        if it not in [2,4,8,12]:continue
        c,err=test(M,f,z,y,m);take=~seen&((err[:,0]>0)|(it==12))
        if not take.any():continue
        seen|=take
        r,_=normals(M,f,z);g=f+z@M['H'];lam=r-g;u=r@W
        h=np.linalg.norm(r,axis=1);rad=np.sqrt(np.maximum(0,(r*u).sum(1))+2**-31*h*h+2**-70)/2
        guard=2**-24*(1+h)
        for move_by,(valid,q,_,off,den) in zip(rivals(p),geom(M,c,m)):
            b=(off-z[:,:p]@q)/den;shift=.5*(u[:,:p]@q)/den
            for i in np.flatnonzero(take&valid):
                rows.append(dict(kind=k,index=ix[i],episode=ix[i]//120,sample=ix[i]%120,step=it,
                    code=c[i].tolist(),rival=(c[i]+move_by).tolist(),reference=data['ref'][ix[i]].tolist(),
                    separation=b[i],shift=shift[i],half_radius=rad[i],guard=guard[i],
                    margin=b[i]+shift[i]-rad[i]-guard[i],minimum=err[i,0],accepted=err[i,0]>0,
                    envelope=err[i,2]>0,witness=z[i].tolist(),multiplier=lam[i].tolist()))
    assert seen.all()
    return pd.DataFrame(rows)
if __name__=='__main__':
    d=pd.concat([log(k) for k in ['road','air','pair']],ignore_index=True)
    t=d.groupby(['kind','index']).margin.transform('min')
    assert abs(t-d.minimum).max()<1.e-10
    d['limiting']=abs(d.margin-t)<1.e-13
    print(d.drop_duplicates(['kind','index']).groupby('kind').accepted.agg(['size','sum']))
    print(d[(d.kind=='road')&d.limiting&d.accepted&(d.separation-2*d.half_radius<0)].iloc[0,:17])
    d.to_csv(res/'explanations.csv.gz',index=False,compression={'method':'gzip','mtime':0})
