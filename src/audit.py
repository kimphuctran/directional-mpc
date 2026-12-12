from native import *
from fractions import Fraction
def reference_boxes():
    out=[]
    for k in ['road','air','pair']:
        M=conf(k);M['interface']=move
        for b in [2,3,4,5,8]:
            for seed in [660151,882097]:
                data=refloop(k,b,M,seed=seed);f=data['f']
                v=data['v'];x=v.clip(-1,1);z=np.where(abs(x)>1-1.e-9,np.sign(x),x)
                _,g=test(M,f,z,np.zeros_like(v),2**(b-1)-1,data['c'])
                out.append((k,b,seed,len(x),sum(g[:,0]>0),sum(g[:,2]>0),abs(data['X']).max()))
    df=pd.DataFrame(out,columns='kind bits seed n pass0 robust max_x'.split());df.to_csv(res/'reference_check.csv',index=False)
    print(df.groupby('kind')[['n','pass0','robust']].sum())
def reference_long():
    records=[];df=pd.read_csv(res/'native.csv.gz')
    for n in [32,64,128]:
        rng=np.random.default_rng(782113);X=rng.uniform(-1,1,(512*9,7))*[.56,.35,.9,.45,.9,.9,.9]
        M,d=long('air',n,X);idx=df.query('N==@n and mode==0 and fold==0')
        A=M['G'];d=d[idx['query']];H=M['H'];F=np.ascontiguousarray(X[idx['query']]@M['F'].T)
        q=make_da(H,A,(-np.ones(2*n),np.ones(2*n)))
        for j,(f,t) in enumerate(zip(F,d)):
            x,I=da_solve(q,f,np.r_[-np.ones(n),-1-t],np.r_[np.ones(n),1-t])
            r=I['lam'];yy=r[n:];c=int(idx.reference.iloc[j]);assert c==nearest(x[:1,None],7)[0,0]
            assert max(abs(yy))<1e6
            # Prove membership by a second, inward-scaled witness, independent of signed support tests.
            v=x.clip(-1,1);u=A@v
            a=min(1.,np.min((1-2**-31-np.sign(u)*t)/np.maximum(abs(u),1.e-15)))
            v*=a;u=A@v+t
            assert np.max(abs(u))<1-2**-34
            # Direct primal-dual norm bound, treating both data and multipliers as represented.
            residual=H@v+f+r[:n]+yy@A
            err=2**-36*(1+max(abs(f))+np.sum(abs(yy))*abs(A).max()+max(abs(r))+n*abs(H).max())
            s=(np.abs(r[:n])*(1-np.sign(r[:n])*v)).sum()+(abs(yy)*(1+2**-34-np.sign(yy)*u)).sum()
            norm=(np.linalg.norm(residual)+np.sqrt(n)*err)*(1+2**-35)
            mu=.09;rad=(norm+np.sqrt(norm**2+4*mu*s*(1+2**-35)))/(2*mu)+1e-10
            dist=min((.5+c*sgn)/7-sgn*v[0] for sgn in [-1,1] if abs(c+sgn)<=7)
            records.append([n,j,c,rad,dist,dist>rad])
    a=pd.DataFrame(records,columns='N id code rad margin verified'.split());a.to_csv(res/'long_check.csv',index=False)
    print(a.groupby('N').verified.sum())
def paired():
    a=pd.read_csv(res/'decisions.csv.gz');a=a[a.bits<=5].copy()
    a['steps']=np.minimum(12,a.step);a['success']=(a.step<15).astype(int);a['gap']=(a.directdual<15).astype(int);a['ep']=a.id//120
    rows=[]
    for k in ['road','air','pair']:
        v=a[a.kind==k];m=v.groupby(['seed','ep','method'])[['steps','success','gap']].sum().unstack()
        n=v.query('method=="hinge"').groupby(['seed','ep']).size().values
        idx=np.random.default_rng(9513).integers(0,len(n),(5000,len(n)))
        for j,y in [('steps','clip'),('success','clip'),('success','directgap')]:
            diff=m[(j,'hinge')].values-(m[(j,y)].values if y=='clip' else m[('gap','hinge')].values)
            d=diff[idx].sum(1)/n[idx].sum(1)
            rows.append([k,j,y,len(n),diff.sum()/n.sum(),*np.percentile(d,[2.5,97.5])])
    a=pd.DataFrame(rows,columns='kind outcome other clusters mean lower upper'.split());print(a);a.to_csv(res/'paired.csv',index=False)
if __name__=='__main__':paired();reference_long();reference_boxes()
