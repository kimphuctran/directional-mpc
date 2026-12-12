"""Fit on design states, choose epoch on validation only, then freeze weights."""
from metric import *
from hashlib import sha256
J=np.array([[1.,1.],[1.,-1.]])
def quant(W):
    a=abs(W).max(0)/127;a[a==0]=1
    return np.rint(W/a).astype('i1'),a
def conf(k):
    M=prepare(model(k,16));H=M['H'];n=len(H);p=M['m']
    U=np.linalg.inv(H);S=np.linalg.inv(U[:p,:p]);D=np.rint(S*2**20)/2**20 if p==2 else np.eye(1)
    if p==2:
        P=J@D@J
        assert np.min(np.diag(P))>abs(P[0,1]) and P[0,1]>0
    W=(U+U.T)*.5+np.eye(n)*2**-16
    w=rat(W);I=rat(np.eye(n));pos(w);pos(32*I-w);pos(w*(rat(H)-rat(np.eye(n)*2**-25))*w-w)
    r={'road':.8,'air':.4,'pair':.2}[k]
    M.update(U=U,W=W,D=D,rho=r,K=np.linalg.inv(H+r*np.eye(n)))
    assert np.max(abs(H))<16 and np.max(abs(M['F']).sum(1))<300
    return M
def rivals(p):
    for i in [-1,0,1]:
        for j in ([-1,0,1] if p==2 else [0]):
            if i or j:yield np.array([i,j][:p])
def move(y,m,D):
    if y.shape[1]==1:return nearest(y,m)
    yn=np.clip(y,-1,1)*m
    j=np.trunc(yn@J/2).astype(int);delta=j@J-yn
    cost=np.sum((delta@D)*delta,1)
    for it in range(10):
        old=j.copy()
        for b in rivals(2):
            new=old+b;d=new@J-yn
            value=np.sum((d@D)*d,1)
            le=(value==cost)&((new[:,0]>j[:,0])|((new[:,0]==j[:,0])&(new[:,1]>j[:,1])))
            update=(abs(new).sum(1)<=m)&((value<cost)|le)
            cost[update]=value[update];j[update]=new[update]
        if np.array_equal(old,j):return j
    raise ArithmeticError('lattice descent')
def geom(M,c,m):
    p=M['m'];D=M['D'];W=M['W'];A=J if p==2 else np.ones((1,1))
    w=c@A
    for b in rivals(p):
        valid=(abs(c+b).sum(1)<=m)
        du=b@A;q=du@D;qw=W[:,:p]@q
        off=((2*w+du)@q)/(2*m)
        yield valid,q,qw,off,np.sqrt(qw[:p]@q)
def normals(M,f,v):
    g=f+v@M['H'];inside=((v==1)&(g<0))|((v==-1)&(g>0))
    if M['m']==1:inside[:,0]=False
    return np.where(inside,0.,g),inside
def test(M,f,v,y,m,c=None):
    if c is None:c=move(v[:,:M['m']],m,M['D'])
    r,_=normals(M,f,v);s=f+v@M['H']+y;W=M['W']
    assert np.all((y==0)|(np.sign(y)==v))
    assert np.max(abs(f))<=4096 and np.max(abs(y))<4096 and np.max(abs(v))<=1
    n=len(W);p=M['m'];a=np.full((len(v),6),np.inf)
    R=[]
    for val in [r,s]:
        z=val@W;norm=np.sqrt(np.sum(val*val,1))
        rad=np.sqrt(np.maximum(0,(z*val).sum(1))+2**-31*norm**2+2**-70)
        R.append((z,norm,rad))
    for valid,q,qw,off,root in geom(M,c,m):
        lhs=off-v[:,:p]@q
        for i,(z,norm,rad) in enumerate(R):
            guard=2**-24*(1+norm)
            d=lhs/root
            b0=d+.5*(z[:,:p]@q/root-rad)-guard
            gap=d-rad-guard
            # Cheap radius inflation for all admissible linear-cost and model perturbations.
            a[valid,3*i]=np.minimum(a[valid,3*i],b0[valid])
            a[valid,3*i+1]=np.minimum(a[valid,3*i+1],gap[valid])
            a[valid,3*i+2]=np.minimum(a[valid,3*i+2],b0[valid]-np.sqrt(32*n)*2**-11)
    return c,a
def trajectory(M,f,init,upto=12):
    r=M['rho'];K=M['K'];z=init.clip(-1,1);u=init-z
    for i in range(1,upto+1):
        a=(r*(z-u)-f)@K
        t=1.6*a-.6*z+u
        z=t.clip(-1,1);u=t-z
        yield i,z,u*r,t
def lossder(M,f,v,c,m):
    # Per-sample hinge on the largest normalised violation for the training label.
    p=M['m'];W=M['W'];r,sat=normals(M,f,v)
    u=r@W;h=np.sqrt(np.maximum(0,np.sum(u*r,1))+1e-14)
    val=np.zeros(len(v));dr=np.zeros_like(v);dv=np.zeros_like(v)
    for ok,q,qw,off,t in geom(M,c,m):
        l=.01/m+.5*h-((off-v[:,:p]@q)+.5*(u[:,:p]@q))/t
        j=ok&(l>val);val[j]=l[j];dr[j]=.5*(u[j]/h[j,None]-qw/t);dv[j,:p]=q/t
    dr[sat]=0
    return val,dv+dr@M['H']
def grad(M,F,A,V,c,m,W):
    t0=A+V@W;loss=0;record=[]
    for i,v,y,t in trajectory(M,F,t0,8):
        if i in (2,4,8):
            l,d=lossder(M,F,v,c,m);loss+=l.mean()
        else:d=0.
        record.append((t,d))
    dt=np.zeros_like(t0)
    for t,d in reversed(record):
        dz=dt+d;du=dt
        rhs=np.where(abs(t)<1,dz,du)
        w=1.6*M['rho']*rhs@M['K'].T
        dt=np.where(abs(record[len(record)-2][0] if len(record)>1 else t0)<1,w-.6*rhs,rhs-w)
        record.pop()
    return loss,V.T@dt/len(V)
def split(M,seed,N):
    x=clouds(M['kind'],N,seed);f=x@M['F'].T;z=-f@M['U']
    sel=(abs(z)>1).any(1);v=ref(M,x[sel]);a=z[sel].clip(-1,1)
    return f[sel],a,z[sel]-a,v
def fit(k):
    M=conf(k);n=len(M['H']);p=M['m'];rho=M['rho']
    f,a,e,v=split(M,470131,6500)
    rhs=v-(v@M['H']+f)/rho-a
    ridge=np.linalg.solve(e.T@e+.001*np.eye(n),e.T@rhs)
    cv={m:move(v[:,:p],m,M['D']) for m in [1,3,7,15]}
    g,ca,ce,cv0=split(M,895217,2000)
    rng=np.random.default_rng(433783);rows=[];best=-1
    def validate(W,tag):
        nonlocal best,star
        q,s=quant(W);t=ca+ce@(q*s)
        total=np.zeros((4,len(g)));tot=0
        for i,z,y,_ in trajectory(M,g,t,8):
            if i in (2,4,8):
                for b,m in enumerate([1,3,7,15]):
                    _,o=test(M,g,z,y,m);total[b]=np.maximum(total[b],(o[:,0]>0))
                tot+=total.sum()
        rows.append((k,tag,tot/(12*len(g))))
        if tag>=0 and tot>best:best=tot;star=W.copy()
    star=ridge.copy();validate(star,-1)
    # Finite difference directional derivative test away from kinks.
    t=rng.standard_normal((n,n))*.04;B=rng.standard_normal((n,n))/n
    def run(Q):return grad(M,f[:40],a[:40],e[:40],cv[7][:40],7,Q)
    eps=1.e-6;fd=(run(t+eps*B)[0]-run(t-eps*B)[0])/(2*eps)
    err=abs(fd-(run(t)[1]*B).sum());print('gradient',k,err,flush=True)
    assert err<1e-4
    for init in [0,1]:
        W=np.zeros_like(ridge) if init==0 else ridge.copy();ma=0;va=0;it=0
        for epoch in range(1,21):
            for ix in np.array_split(rng.permutation(len(f)),int(np.ceil(len(f)/128))):
                m=rng.choice([1,3,7,15]);_,d=grad(M,f[ix],a[ix],e[ix],cv[m][ix],m,W)
                it+=1;ma=.9*ma+.1*d;va=.999*va+.001*d*d
                W-=.012*(1-.8*epoch/20)*(ma/(1-.9**it))/(np.sqrt(va/(1-.999**it))+1e-8)
            if epoch%4==0:validate(W,init*20+epoch)
    q,s=quant(star)
    np.savez(res/(k+'_fit.npz'),C=q,scale=s,real=star,ridge=ridge,D=M['D'],rho=rho,grad_error=err)
    print(rows,flush=True);return rows
if __name__=='__main__':
    a=[]
    for k in ['road','air','pair']:a+=fit(k)
    pd.DataFrame(a,columns=['kind','epoch','score']).to_csv(res/'validation.csv',index=False)
