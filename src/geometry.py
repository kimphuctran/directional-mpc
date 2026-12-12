from learn import *
from fractions import Fraction as R
def grid(m):return np.array([(i,j) for i in range(-m,m+1) for j in range(-m,m+1) if abs(i)+abs(j)<=m])
def facets(P,m,allrows=False):
    # Positive-length intersection of each proposed bisector with the other halfspaces.
    # A finite set of strict winners in the plane has irredundant inequalities exactly on edges.
    a,b,c=int(P[0,0]),int(P[0,1]),int(P[1,1])
    assert min(a,c)>0 and a*c>b*b
    if not allrows:assert abs(b)<=min(a,c)
    pts=[tuple(map(int,t)) for t in grid(m)];out=[]
    for i,j in pts:
        rows=[]
        for x,y in ([(h-i,k-j) for h,k in pts] if allrows else [tuple(map(int,u)) for u in rivals(2)]):
            if (not x and not y) or abs(i+x)+abs(j+y)>m:continue
            u=a*x+b*y;v=b*x+c*y
            rows.append((x,y,2*u,2*v,u*x+v*y))
        for x,y,u,v,h in rows:
            # Bisector in coordinates measured relative to (i,j).
            den=u*u+v*v;lo=None;hi=None;skip=False
            for _,_,s,t,d in rows:
                A=t*u-s*v;B=d*den-h*(s*u+t*v)
                if A==0 and B<0:skip=True;break
                if A:
                    f=R(B,den*A)
                    if A>0:hi=f if hi is None else min(hi,f)
                    else:lo=f if lo is None else max(lo,f)
            if not skip and (lo is None or hi is None or lo<hi):out.append([m,i,j,x,y])
    return out
def oracle(M):
    T=np.load(res/'pair_hold.npz');H=M['H'];D=M['D'];f=T['f'];v=T['v']
    ix=np.flatnonzero(abs(f@M['U']).max(1)>1)
    ids=np.r_[ix,np.flatnonzero(abs(f@M['U']).max(1)<=1)[:len(ix)]]
    P=grid(7);W=P@J/7;q=make_da(H[2:,2:]);rows=[]
    for i in ids:
        ff=f[i];x=v[i,:2];h=ff[2:]+W@H[:2,2:]
        y=np.array([da_solve(q,u)[0] for u in h])
        plans=np.column_stack([W,y]);val=((.5*plans@H+ff)*plans).sum(1)
        z=val.min()
        picks={'schur':D,'legacy':np.diag([4.,1.]),'effort':J@np.diag([.21,.16])@J/4}
        for name,Q in picks.items():
            idx=np.sum((W-x)@Q*(W-x),axis=1).argmin()
            if name=='schur':assert np.array_equal(P[idx],T['ref'][i])
            rows.append([i,bool(i in ix),name,val[idx]-z,sum(abs(P[idx]))<7,idx,np.argmin(val)])
    a=pd.DataFrame(rows,columns='id constrained metric regret interior code best'.split())
    print(a.groupby(['constrained','metric']).regret.agg(['mean','max',lambda t:(t>1.e-9).sum()]))
    a.to_csv(res/'value.csv',index=False)
if __name__=='__main__':
    M=conf('pair');P=(J@M['D']@J*2**20).astype(int);print(P)
    edges=[]
    for m in [1,3,7,15]:
        a=facets(P,m);edges+=a
        if m<=7:assert sorted(a)==sorted(facets(P,m,True))
    t=pd.DataFrame(edges,columns='m i j dx dy'.split());t.to_csv(res/'edges.csv',index=False)
    print(t.groupby(['m','i','j']).size().groupby('m').agg(['min','max','mean']))
    oracle(M)
