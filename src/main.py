from gate import *
import json
def refloop(k,bits,M,B=80,T=120,group='shift',seed=71021,nonlinear=False):
    road=k!='air';m=2**(bits-1)-1
    init,D,noise,G,factors=generate('road' if road else 'air',group,B,T,seed)
    st=init.copy();Xs=[];F=[];paths=[];codes=[];vs=[];wrong=[];p=M['m']
    # Pair uses nominal dynamics, with measurement noise and a gust.
    if k=='pair':factors[:]=1.
    dyn=[plant('road' if road else 'air',a)[:3] for a in factors]
    AA,BB,EE=map(np.asarray,zip(*dyn))
    opt=make_da(M['H'])
    prev=np.zeros((B,p));actual=prev.copy();us=[]
    for j in range(T):
        x=st.copy()
        if not road:x[:,2]-=D[j]
        obs=x+noise[j]
        obs=np.column_stack([obs,D[j]]) if road else np.column_stack([obs]+[D[min(j+step,T-1)]-D[j] for step in (4,8,12)])
        X=obs/M['sx'];Xs.append(X);paths.append(st.copy())
        f=np.ascontiguousarray(X@M['F'].T);F.append(f)
        v=np.array([da_solve(opt,u)[0] for u in f])
        c=M['interface'](v[:,:p],m,M['D']);codes.append(c);vs.append(v)
        cmd=c/m;us.append(cmd.copy())
        if nonlinear:
            # One-sample transport delay, backlash/play, dead zone and a near-Nyquist gust
            actual=np.clip(actual,prev-.025,prev+.025);prev=cmd.copy()
            cmd=np.sign(actual)*np.maximum(0,abs(actual)-.025)/.975
            G[j]+=(.32 if road else .024)*np.sin(.86*np.pi*j+.3)
        
        if p==2:
            J=np.array([[1.,1.],[1.,-1.]])
            naive=np.floor(.5*m*(v[:,:2]@J)+.5).astype(int);wrong.append(np.any(c!=naive,axis=1))
            st=st@M['A'].T+(cmd@J)@M['B'].T+D[j,:,None]*M['E'][:,0]+G[j,:,None]*M['E'][:,1]
        else:
            st=np.einsum('bij,bj->bi',AA,st)+BB*cmd
            st+=EE[:,:,0]*D[j,:,None]+EE[:,:,1]*G[j,:,None] if road else EE[:,:,0]*G[j,:,None]
    X=np.stack(Xs,axis=1);P=np.stack(paths,axis=1);C=np.stack(codes,axis=1)
    err=P[:,:,0] if road else np.rad2deg(P[:,:,2]-D.T)
    return dict(X=X.reshape(-1,X.shape[-1]),f=np.stack(F,axis=1).reshape(-1,len(M['H'])),v=np.stack(vs,axis=1).reshape(-1,len(M['H'])),c=C.reshape(-1,p),rms=np.sqrt(np.mean(err**2,1)),peak=abs(err).max(1),disagree=np.sum(wrong),track=err[0],change=abs(np.diff(np.array(us),axis=0)).sum(2).mean(0))
