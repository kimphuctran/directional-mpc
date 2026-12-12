"""ADMM iterations for proposals."""
from models import *
def Gmat(n,slew):
    return np.vstack([np.eye(n),np.eye(n)-np.eye(n,k=-1)]) if slew else np.eye(n)
def bounds(n,p,h):
    B=len(p);lo=-np.ones((B,n));hi=-lo
    if h is not None:
        a=np.full((B,n),h,dtype=float);b=-a;a[:,0]+=p;b[:,0]+=p
        return np.hstack([lo,b]),np.hstack([hi,a])
    return lo,hi
def admm(H,f,prev,h,steps,rho=1.,relax=1.):
    n=len(H);G=Gmat(n,h is not None);lo,hi=bounds(n,prev,h)
    W=np.linalg.inv(H+rho*G.T@G)
    z=np.zeros_like(lo);u=z.copy()
    for it in range(max(steps)):
        v=(rho*(z-u)@G-f)@W
        y=relax*(v@G.T)+(1-relax)*z
        z=np.clip(y+u,lo,hi);u+=y-z
        if it+1 in steps:yield it+1,v.copy(),u*rho
