"""Planar nonlinear plant with rear differential force and a combined tyre limit."""
from learn import *
from stress import governor
def run():
    N=16;M=conf('pair');opt=make_da(M['H']);T=160;B=192;rows=[]
    for seed,level in [(915301,'regular'),(315781,'regular'),(915301,'low'),(315781,'low')]:
        for tag in (['ideal','circle'] if level=='regular' else ['ideal','circle','reduced']):
            st,D,noise,G,factors=generate('road','stress',B,T,seed)
            V0=factors[:,0]*15;V=None
            mu=np.random.default_rng(seed+10).uniform(.40,.85,B) if level=='regular' else np.random.default_rng(seed+10).uniform(.25,.39,B)
            path=[];clip=[];deficit=[];peak=[];cmd=[]
            for j in range(T):
                d=D[j]
                V=governor(d,V0,V,1.5 if tag=='reduced' else 2.0)
                X=np.column_stack([st+noise[j],d])/M['sx']
                a=np.array([da_solve(opt,f)[0] for f in X@M['F'].T])
                q=move(a[:,:2],7,M['D'])/7;us,uy=q.T
                path.append(st[:,0].copy());cmd.append(q)
                def fun(x,stats=False):
                    e,p,v,r,del_t=x.T;_,l,h=factors.T
                    limit=mu*1575*9.81
                    Ff=limit*1.6/2.8;Fr=limit*1.2/2.8
                    yf=Ff*np.tanh(38000*l*(del_t-np.arctan((v+1.2*r)/V))/Ff)
                    yr=Fr*np.tanh(-66000*l*np.arctan((v-1.6*r)/V)/Fr)
                    # Static load split and lateral-force priority. Opposite rear forces.
                    available=np.sqrt(np.maximum(Fr**2-yr**2,0))/2
                    request=1800*uy/1.6
                    fx=request.clip(-available,available) if tag!='ideal' else request
                    if stats:
                        clip.append(abs(request)>available)
                        deficit.append(1.6*abs(request-fx))
                        peak.append(np.hypot(fx,yr/2)/(Fr/2))
                    assert np.min(1-e*d)>.4
                    return np.column_stack([V*np.sin(p)+v*np.cos(p),r-d*(V*np.cos(p)-v*np.sin(p))/(1-e*d),
                   (yf+yr)/1575-V*r+G[j],(1.2*yf-1.6*yr+1.6*fx)/2875,np.clip((.105*us-del_t)/(.14*h),-.55,.55)])
                for step in range(3):
                    dt=.08/3;k1=fun(st,step==0);k2=fun(st+.5*dt*k1);k3=fun(st+.5*dt*k2);k4=fun(st+dt*k3)
                    st+=dt/6*(k1+2*k2+2*k3+k4)
            x=np.array(path);a=np.max(np.abs(x),0)
            rows.append(pd.DataFrame(dict(level=level,seed=seed,id=np.arange(B),tag=tag,mu=mu,rms=np.sqrt(np.mean(x*x,0)),peak=a,depart=a>1.75,clips=np.sum(clip,0),loss=np.max(deficit,0),ratio=np.max(peak,0),yaw=np.sum(np.array(cmd)[:,:,1]!=0,0))))
            print(seed,tag,rows[-1].depart.sum(),rows[-1].clips.sum(),a.max(),flush=True)
    pd.concat(rows).to_csv(res/'tyres.csv',index=False)
if __name__=='__main__':run()
