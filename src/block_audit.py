from native import *
lib2=ct.CDLL(str(src/'block_audit.so'))
def check_all():
    table=pd.read_csv(res/'blocks.csv.gz').query('mode==2 and fold==0')
    out=[]
    for (n,s),data in table.groupby(['N','seed']):
        n=int(n);s=int(s)
        u=np.random.default_rng(s).uniform(-1,1,(1024*9,7))*[.56,.35,.9,.45,.9,.9,.9]
        M,d=long('air',n,u);ix=data['query'].values;d=d[ix];F=(u@M['F'].T)[ix]
        A=M['G'];X=np.load(res/f'block_{n}_{s}.npz')['X']
        def audit(V,L,Y,sel):
            mar=np.zeros(len(V));arr=[M['H'],A,M['W'],F[sel],d[sel],V,L,Y]
            arr=[np.ascontiguousarray(t) for t in arr]+[np.ascontiguousarray(data.reference.values[sel],dtype='i4')]
            st=lib2.block_audit(n,len(V),*map(ptr,arr),ptr(mar))
            assert st==0,(n,s,st)
            print(n,s,len(V),mar.min(),sum(mar<=0),flush=True)
            return mar
        v=X[:,0].clip(-1,1);z=v@A.T
        a=np.minimum(1.,((1-2**-38-np.sign(z)*d)/np.maximum(abs(z),1.e-15)).min(1))
        v*=a[:,None]
        ref=audit(v,X[:,1],X[:,2],np.ones(len(X),bool))
        sel=data.step.values>0
        lift=np.full(len(X),np.nan);lift[sel]=audit(X[sel,3],X[sel,4],X[sel,5],sel)
        out.append(pd.DataFrame(dict(N=n,seed=s,index=data['index'].values,reference=ref,lift=lift)))
        pd.concat(out).to_csv(res/'block_check.csv',index=False)
    assert (pd.concat(out).reference>0).all() and (pd.concat(out).lift.dropna()>0).all()
if __name__=='__main__':check_all()
