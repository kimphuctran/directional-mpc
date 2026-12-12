from scenarios import *
import daqp, os, time
from pathlib import Path
src=Path(__file__).parent.resolve()
res=src.parent/'results'
def model(kind,N):
    A,B,E,Q,R,dt,tau,U,sx=plant('road' if kind=='pair' else kind)
    n=len(A);nx=len(sx); m=1
    B=B[:,None];R=np.array([[R]])
    if kind=='pair':
        from scipy.linalg import logm
        # Supplementary yaw moment (a normalised control channel).
        M=np.eye(n+1); M[:n,:n]=A; M[:n,n]=B[:,0]
        M=logm(M).real
        M[:n,n]=0;M[3,n]=dt*1800./2875.
        B=np.column_stack([B,expm(M)[:n,n]])
        T=np.array([[1.,1.],[1.,-1.]])*.5
        R=T.T@np.diag([.21,.16])@T
        B=B@T;m=2
    P=solve_discrete_are(A,B,Q,R);P=(P+P.T)/2
    D=np.zeros((n,nx));Y=np.eye(n,nx);G=np.zeros((n,m*N))
    if kind!='air':D[:,-1]=E[:,0]
    H=np.kron(np.eye(N),R);F=np.zeros((m*N,nx));lane=[];den=[];yaw=[];bias=[]
    for i in range(N):
        Y=A@Y+D; G=A@G;G[:,i*m:(i+1)*m]+=B
        if kind=='air':
            Y[2,4:]=0
            k=min(3,(i+1)//4)
            if k:Y[2,3+k]=-1
        W=P if i==N-1 else Q
        H+=G.T@W@G; F+=G.T@W@Y
        yaw.append(G[min(3,n-1)].copy());bias.append(Y[min(3,n-1)].copy()*sx)
        lane.append(G[0].copy());den.append(Y[0].copy()*sx)
    return dict(A=A,B=B,E=E,Q=Q,P=P,R=R,H=(H+H.T)*.5,F=F*sx,sx=sx,N=N,m=m,kind=kind,lane=np.array(lane),den=np.array(den),yaw=np.array(yaw),bias=np.array(bias))
def clouds(kind,n,seed):
    rng=np.random.default_rng(seed)
    d=len(plant('road' if kind=='pair' else kind)[-1]);x=rng.uniform(-1,1,(n,d)); return x*rng.uniform(.10,1.15,(n,1))
def make_da(H,M=None,bounds=None):
    n=len(H);M=np.empty((0,n)) if M is None else M
    lo,hi=(-np.ones(n),np.ones(n)) if bounds is None else bounds
    opt=daqp.Model();opt.settings={'primal_tol':1e-10,'dual_tol':1e-12,'iter_limit':4000}
    assert opt.setup(np.ascontiguousarray(H),np.zeros(n),np.ascontiguousarray(M),hi,lo)[0]>=0
    return opt
def da_solve(opt,f,lo=None,hi=None):
    if lo is None:s=opt.update(f=f)
    else:s=opt.update(f=f,blower=lo,bupper=hi)
    assert s>=0
    v,_,flag,info=opt.solve()
    if flag!=1: raise ArithmeticError((flag,info['iterations']))
    return v,info
def nearest(y,m):
    # y is a matrix of first transformed controls
    if y.shape[1]==1:return np.clip(np.floor(y*m+.5),-m,m).astype(int)
    # transformed grid = two independent coordinates with common parity
    a=np.clip(y,-1.,1.)*m
    j=np.clip(2*np.floor(a/2+.5),1-m,m-1).astype(int)
    k=np.clip(2*np.floor(a/2)+1,-m,m).astype(int)
    ev=np.sum((j-a)**2*[4.,1.],axis=1)<=np.sum((k-a)**2*[4.,1.],axis=1)
    w=np.where(ev[:,None],j,k)
    return np.column_stack([w[:,0]+w[:,1],w[:,0]-w[:,1]])//2
def physical(c,m):
    return c/m
def ref(model,X):
    h=model['H']; opt=make_da(h)
    FF=np.ascontiguousarray(X@model['F'].T)
    return np.array([da_solve(opt,f)[0] for f in FF])
