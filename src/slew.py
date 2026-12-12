from metric import *
from tie import certify_tie
def Anderson(H,f,prev,h,steps,rho=1.,relax=1.65,mem=4):
    n=len(H);G=Gmat(n,True);lo,hi=bounds(n,prev,h)
    W=np.linalg.inv(H+rho*G.T@G)
    t=np.zeros_like(lo);df=[];da=[]
    for it in range(1,max(steps)+1):
        z=np.clip(t,lo,hi);u=t-z
        v=(rho*(z-u)@G-f)@W
        b=t+relax*(v@G.T-z)
        if it in steps:yield it,v.copy(),(b-np.clip(b,lo,hi))*rho
        r=b-t
        if it>1 and mem:
            da=(da+[b-lastb])[-mem:];df=(df+[r-lastr])[-mem:]
            g=np.stack(df,1);y=np.stack(da,1);a=g@g.transpose(0,2,1)
            reg=np.trace(a,axis1=1,axis2=2)*1e-5+1e-18
            co=np.linalg.solve(a+np.eye(len(da))[None]*reg[:,None,None],g@r[:,:,None])
            t=b-(co.transpose(0,2,1)@y)[:,0]
        else:t=b
        lastb=b;lastr=r

def signed_cd(H,f,v,y,lo,hi,G,k,sweeps=3):
    y=y.copy();u=v@G.T
    r=f+v@H+y@G
    for j in range(sweeps):
        for i in reversed(range(G.shape[0])):
            d=G[i]; den=d@d
            p=y[:,i]-r@d/den
            a=np.maximum(0,p-2*k*(hi[:,i]-u[:,i])/den)+np.minimum(0,p+2*k*(u[:,i]-lo[:,i])/den)
            r+=(a-y[:,i])[:,None]*d
            y[:,i]=a
    return y

def directions(G,F,H,v,y,p,h,lo,hi,W,ns=3,drop=True,dual=False):
    n=len(H)
    j=np.rint(v[:,0]*127);a=np.maximum(-127,np.rint(p*127)-int(h*127));b=np.minimum(127,np.rint(p*127)+int(h*127));j=j.clip(a,b)
    ok=np.ones(len(p),bool)
    Ys=[]
    smax=0
    for x in [-1,1]:
        skip=(j==(a if x<0 else b));z=(x*j+.5)/127-x*v[:,0]
        t=y.copy();u=v@G.T
        if drop:t[:,[0,n]]=0
        r=v@H+F+t@G
        V=G@W;ds=np.diag(V@G.T)
        for it in range(ns):
            tau=np.maximum(0,(2*z+x*(r@W)[:,0])/W[0,0])
            if dual:tau[:]=0.
            r[:,0]-=x*tau
            for i in (reversed(range(2*n)) if it%2==0 else range(2*n)):
                old=t[:,i];g=old-r@V[i]/ds[i]
                a=1 if dual else 2
                new=np.maximum(g-a*(hi[:,i]-u[:,i])/ds[i],0)+np.minimum(g+a*(u[:,i]-lo[:,i])/ds[i],0)
                r+=(new-old)[:,None]*G[i]
                t[:,i]=new
            r[:,0]+=x*tau
        s=(t*(np.where(t>0,hi,lo)-u)).sum(1)
        den=2*z+x*(r@W)[:,0]
        ok&=skip|(den>np.sqrt(np.maximum(0,((r@W*r).sum(1)+4*s)*W[0,0])))
        Ys.append(t)
    return ok,Ys
def certify(M,w,ys,W,gap=False):
    f,d,_,c,p,D,L,m=w
    yc=np.ascontiguousarray(np.stack(ys,axis=1));r=np.empty(len(f))
    err=lib.rateproof(d.shape[1],len(f),*[ptr(a) for a in [M['H'],W,f,d,yc,c,p]],ct.c_int64(D),ct.c_int64(L),m,2 if gap else int(np.count_nonzero(W)==len(W)),ptr(r))
    assert err==0
    return r>0
def run():
    rows=[];details=[];ms=[]
    for group,seed,previous in [('legacy',9023,358),('fresh',791429,191729)]:
        rng=np.random.default_rng(previous)
        for k,rho in [('road',5.),('air',1.)]:
            M=prepare(model(k,16));H=M['H'];n=16;G=Gmat(n,True);jobs,l=metrics(M)
            if group=='legacy':ms.append([k,np.linalg.cond(H),M['k'],l])
            f=np.ascontiguousarray(clouds(k,3000,seed)@M['F'].T)
            for h in (.25,.5,32/127,64/127):
                p=rng.integers(-127,128,len(f))/127
                lo,hi=bounds(n,p,h);opt=make_da(H,G[n:],(lo[0].copy(),hi[0].copy()))
                V=[];Y=[]
                for b,c,d in zip(f,lo,hi):
                    v,t=da_solve(opt,b,c,d);V.append(v);Y.append(t['lam'])
                V=np.array(V);Y=np.array(Y);w0=witness(M,f,V,Y,p,h,127,power=41);ref=w0[3][:,0]
                chk=check(M,w0)[:,0]>0
                done=certify(M,w0,[Y,Y],jobs['full'])
                print('Reference',sum(~chk),sum(~(done|chk)),flush=True)
                for idx in np.flatnonzero(~(done|chk)):certify_tie(H,f[idx],G,Y[idx],p[idx],h,idx,ref[idx])
                lim=(np.abs(V[:,0]-p)>=h-1.e-8)|(np.abs(V[:,0])>=1-1.e-8)
                for mem in [0,6]:
                    for it,x,y in (Anderson(H,f,p,h,[10,20,40],rho,1.65,mem) if mem else admm(H,f,p,h,[10,20,40],rho,1.65)):
                        w=witness(M,f,x,y,p,h,127);v=w[1]/w[-2]
                        u=x@G.T
                        st=(np.maximum(u-hi,lo-u).max(1)<1.e-8)&(np.abs(y*(np.where(y>0,hi,lo)-u)).max(1)<1.e-8)&(abs(x@H+f+y@G).max(1)<1.e-8)
                        change=(w[3][:,0]!=ref)
                        gap=abs(v-V).max(1)
                        def score(tag,t):
                            assert not (t&change).any()
                            rows.append([group,k,h,mem,it,tag,len(t),sum(t),sum(t&~st),sum(t&(gap>1e-4)),sum(t&~lim),sum(t&change),sum(change)])
                            if tag=='full_cd':
                                details.append(pd.DataFrame(dict(group=group,plant=k,h=h,mem=mem,it=it,id=np.arange(len(t)),accepted=t,ref=ref,proposal=w[3][:,0],outside=~st,gap=gap,first_limit=lim)))
                        score('original',check(M,w,2)[:,0]>0)
                        score('gap',certify(M,w,[y,y],jobs['full'],True))
                        yc=signed_cd(H,f,v,y,lo,hi,G,M['k'])
                        score('radial_cd',certify(M,w,[yc,yc],jobs['iso']))
                        for mat,W in jobs.items():
                            if mat=='full':score('full_shared',certify(M,w,[y,y],W))
                            for s in [0,3]:
                                if s==0 and mat=='jac':continue
                                _,ys=directions(G,f,H,v,y,p,h,lo,hi,W,s)
                                score(mat+('_cd' if s else '_drop'),certify(M,w,ys,W))
                        assert mat=='full' and s==3
                        score('matched_gap',certify(M,w,ys,jobs['full'],True))
                        _,yg=directions(G,f,H,v,y,p,h,lo,hi,jobs['full'],3,False,True)
                        score('optim_gap',certify(M,w,yg,jobs['full'],True))
                        score('optim_dir',certify(M,w,yg,jobs['full']))
                print(group,k,h,flush=True)
                pd.DataFrame(rows,columns='group kind h memory step method n passed nonkkt plan_far away errors raw'.split()).to_csv(res/'rate.csv',index=False)
    pd.DataFrame(ms,columns='kind cond curvature jac'.split()).to_csv(res/'metric.csv',index=False)
    pd.concat(details).to_csv(res/'rate_detail.csv.gz',index=False,compression={'method':'gzip','mtime':0})
if __name__=='__main__':run()
