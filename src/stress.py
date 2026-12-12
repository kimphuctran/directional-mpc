from models import *
def governor(d,V0,prior,budget):
    # Upper bound on future unsigned curvature from the current sample only.
    dt=.08;g=np.arange(17)*dt;L=.013;cap=.01584
    envelope=np.sqrt(budget/np.minimum(cap,np.abs(d[:,None])+L*g))+3*g
    target=np.minimum(V0,envelope.min(1))
    v=target if prior is None else np.minimum(prior+1.5*dt,target)
    if prior is not None:assert np.min(v-prior)>-3*dt-1e-10
    assert np.max(v*v*abs(d))<=budget+1e-9
    return v
def simulate(B,seed,tag,budget=2.2):
    N=16;T=160; M=model('road',N);H=M['H'];dt=.08
    st,D,noise,G,factors=generate('road','stress',B,T,seed)
    assert np.max(abs(np.diff(D,axis=0)))<=.013*dt
    V0=factors[:,0]*15;V=None;turn=tag in ['yaw','both'];gov=tag in ['gov','both']
    use=tag not in ['original','gov']
    base=make_da(H);L=M['lane'];I=np.eye(N);Y=M['yaw']
    A=np.block([[I,0*I],[L,-I],[-L,-I],[0*I,I]])
    lo=np.r_[-np.ones(N),np.full(2*N,-1e20),np.zeros(N)]
    hi=np.r_[np.ones(N),np.full(2*N,1.75),np.full(N,1e20)]
    Hs=block_diag(H,I*200)
    soft=make_da(Hs,A,(lo.copy(),hi.copy()))
    Y0=np.hstack([Y,I*0])
    Ay=np.vstack([A,Y0])
    yaw=make_da(Hs,Ay,(np.r_[lo,-np.ones(N)],np.r_[hi,np.ones(N)]))
    path=[];uses=np.zeros(B,int);fail=np.zeros(B,int);peak=np.zeros(B);speeds=[];yr=[];av=[]
    for j in range(T):
        V=governor(D[j],V0,V,budget) if gov else V0
        factors[:,0]=V/15
        speeds.append(V.copy());path.append(st[:,0].copy());yr.append(V*st[:,3])
        X=np.column_stack([st+noise[j],D[j]])/M['sx']
        f=np.ascontiguousarray(X@M['F'].T)
        v=np.array([da_solve(base,b)[0] for b in f])
        if use:
            den=X@M['den'].T;bias=X@M['bias'].T
            violate=np.max(abs(v@L.T+den),1)>1.75
            if turn:violate|=(np.max(abs(v@Y.T+bias),1)>4./V)
            for i in np.flatnonzero(violate):
                hi[N:3*N]=np.r_[1.75-den[i],1.75+den[i]]
                ff=np.r_[f[i],np.full(N,0. if tag=='l2' else 50.)]
                val=None
                if turn:
                    lower=np.r_[lo,-4./V[i]-bias[i]];upper=np.r_[hi,4./V[i]-bias[i]]
                    s=yaw.update(f=ff,blower=lower,bupper=upper)
                    if s>=0:
                        t,_,flag,_=yaw.solve()
                        if flag==1 and max(np.max(Ay@t-upper),np.max(lower-Ay@t))<1e-6:val=t
                    if val is None:fail[i]+=1
                if val is None:val=da_solve(soft,ff,lo,hi)[0]
                assert np.max(A@val-hi)<1e-6 and np.max(lo-A@val)<1e-6
                v[i]=val[:N];uses[i]+=1;peak[i]=max(peak[i],max(val[N:]))
        u=nearest(v[:,:1],127).ravel()/127
        fun=lambda z:deriv('road',z,u,D[j],G[j],factors)
        av.append(fun(st)[:,2]+V*st[:,3])
        for _ in range(3):
            h=dt/3;k1=fun(st);k2=fun(st+.5*h*k1);k3=fun(st+.5*h*k2);k4=fun(st+h*k3)
            st+=h/6*(k1+2*k2+2*k3+k4)
    err=np.array(path).T;pk=np.max(abs(err),1);S=np.array(speeds).T
    return pd.DataFrame(dict(seed=seed,id=np.arange(B),tag=tag,rms=np.sqrt(np.mean(err**2,1)),peak=pk,exc=pk>1.75,uses=uses,drop=fail,slack=peak,speed=S.mean(1),initial_reduction=V0-S[:,0],peak_proxy=np.max(abs(np.array(yr)),0),peak_acc=np.max(abs(np.array(av)),0))),err,S
if __name__=='__main__':
    rows=[];sample={}
    for B,s in [(256,58103),(512,119319),(512,772001)]:
        for tag in ['original','l2','mixed','yaw','gov','both']:
            df,e,V=simulate(B,s,tag);rows.append(df)
            if tag=='original':idx=df.peak.argmax()
            sample[f'e{s}_{tag}']=e[idx];sample[f's{s}_{tag}']=V[idx]
            print(s,tag,df.exc.sum(),df.peak.max(),df.rms.mean(),df.uses.sum(),df['drop'].sum(),df.speed.mean(),flush=True)
            pd.concat(rows).to_csv(res/'stress.csv',index=False)
    np.savez(res/'stress_traces.npz',**sample)
