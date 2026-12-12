"""Finite zonotope proof using ball arithmetic on the stored road model."""
from main import *
from flint import arb,arb_mat,ctx
ctx.prec=180
def am(x):return arb_mat(np.asarray(x).tolist())
def upper(x):return float(x.upper())+1.e-13
def proof(M):
    A,B,E,Q,P,R=[M[k] for k in ['A','B','E','Q','P','R']]
    K=-np.linalg.solve(R+B.T@P@B,B.T@P@A)
    F=am(A)+am(B)*am(K)
    J=am(np.eye(5));G=am(np.column_stack([B,E,np.eye(5)]))
    limits=[arb(41)/1000+arb(1)/14,arb(33)/10000,arb(35)/100]+[arb(1)/100000]*5
    L=am(np.vstack([np.eye(5),K]));z=[arb(0) for _ in range(6)]
    for i in range(80):
        a=L*J*G
        for j in range(6):z[j]+=sum(abs(a[j,k])*d for k,d in enumerate(limits))
        J=F*J
    a=J*G
    ratio=[sum(abs(a[j,k])*d for k,d in enumerate(limits))/limits[3+j] for j in range(5)]
    eta=arb(1)/1000;assert all(r<eta for r in ratio)
    bound=[t/(1-eta) for t in z]
    assert bound[0]<arb(23)/100 and 15*bound[3]<arb(28)/10 and bound[5]<arb(92)/100
    # Compare exact lifted rows with stored coefficients for states, curvature and inputs.
    Y=am(np.eye(5,6));T=am(np.zeros((5,16)));DD=am(np.column_stack([np.zeros((5,5)),E[:,0]]))
    errors=[]
    for i in range(16):
        Y=am(A)*Y+DD
        U=np.zeros((5,16));U[:,i]=B[:,0]
        T=am(A)*T+am(U)
        for j,key,d in [(0,'lane','den'),(3,'yaw','bias')]:
            err=sum(abs(Y[j,l]-arb(float(M[d][i,l]))/float(M['sx'][l])) for l in range(6))
            err+=sum(abs(T[j,l]-float(M[key][i,l])) for l in range(16))
            assert err<arb(1)/10**10
            errors.append(upper(err))
    print('K',K,'support',[upper(x) for x in bound],'eta bounds',[upper(x) for x in ratio],flush=True)
    (res/'roadset.json').write_text(json.dumps(dict(K=K.tolist(),support=[upper(t) for t in bound],ratio=[upper(t) for t in ratio],lift=max(errors)),indent=2))
    return K
def run():
    M=prepare(model('road',16));K=proof(M);A,B,E=[M[k] for k in ['A','B','E']]
    Z=np.vstack([M['lane'],15*M['yaw']]);den=np.vstack([M['den'],15*M['bias']])
    h=np.repeat([.25,3],16);lo=-np.r_[np.ones(16),h];hi=-lo
    q=make_da(M['H'],Z,(lo.copy(),hi.copy()))
    rng=np.random.default_rng(74497);trajectories=[]
    for b,period,bits in [(b,j,r) for b,j in [(4,0),(5,0),(8,0),(4,11)] for r in [20,24]]:
        rng=np.random.default_rng(74497);m=2**(b-1)-1
        st=np.zeros((96,5))
        for _ in range(80):
            w=rng.choice([-1,1],(96,3))*[.041+1/14,.0033,.35]
            st=st@(A+B@K).T+w@np.column_stack([B,E]).T
        for i in range(120):
            cur=rng.uniform(-.0033,.0033,(96,1));gust=rng.uniform(-.35,.35,(96,1))
            fx=st@K.T;X=np.column_stack([st,cur])/M['sx'];cost=X@M['F'].T;bias=X@den.T
            u=[];band=[];cert=[]
            fail=[];forced=[];mat=[]
            for j,(f,t) in enumerate(zip(cost,bias)):
                lo[16:]=-h-t;hi[16:]=h-t
                lo[0]=fx[j,0]-.04;hi[0]=fx[j,0]+.04
                skip=bool(period and (j+i)%period==0);forced.append(skip)
                try:
                    if skip:raise ArithmeticError('injected loss')
                    v,info=da_solve(q,f,lo,hi)
                    if not np.all(np.isfinite(v)) or np.max(abs(t+Z@v)-h)>1e-8 or abs(v[0]-fx[j,0])>.040001:raise ArithmeticError('invalid')
                    mat.append(np.clip(v,lo[:16],hi[:16]));fail.append(False)
                except ArithmeticError:
                    mat.append(np.zeros(16));fail.append(True)
            v=np.array(mat)
            l=-np.ones_like(v);r=-l;l[:,0]=fx[:,0]-.04;r[:,0]=fx[:,0]+.04
            v=np.where(abs(v-r)<1e-9,r,np.where(abs(v-l)<1e-9,l,v))
            raw=cost+v@M['H']
            raw=np.where(((v==r)&(raw<0))|((v==l)&(raw>0)),0,raw)
            # Absolute allowance for the stored model, F x, input signal error and rounding.
            # State rows must be strictly slack at this witness; otherwise use the backup.
            assert np.max(abs(cost))<4096 and np.max(abs(X))<10
            bound=(np.linalg.norm(raw,axis=1)+np.sqrt(16)*2.**(9-bits))/.2+1e-8
            x0=v[:,0:1];j0=nearest(x0,m).ravel()
            safe=((j0==-m)|(x0[:,0]-(j0-.5)/m>bound))&((j0==m)|((j0+.5)/m-x0[:,0]>bound))
            safe&=np.all(abs(v@Z.T+bias)<=h-1e-8,1)&~np.array(fail)
            u=np.where(safe[:,None],x0,fx);hat=nearest(u,m)/m
            band=(abs(x0[:,0]-fx[:,0])>.039999)&(~np.array(fail))
            xp=st@A.T+hat@B.T+np.column_stack([cur,gust])@E.T
            assert np.max(abs(xp[:,0]))<=.25 and np.max(abs(xp[:,3]))*15<=3.
            trajectories.append(pd.DataFrame(dict(bits=b,step=i,episode=np.arange(96),error=xp[:,0],proxy=15*xp[:,3],input=hat[:,0],limited=band,forced=forced,backup=~safe,period=period,precision=bits)))
            st=xp
    d=pd.concat(trajectories);d.to_csv(res/'roadset.csv.gz',index=False,compression={'method':'gzip','mtime':0});print(d.groupby('bits').limited.sum())
if __name__=='__main__':run()
