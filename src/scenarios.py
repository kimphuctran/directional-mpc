"""Vectorised matched closed loops. Commands are rounded only after optimisation."""
from plant import *
import pandas as pd
def generate(kind,group,B,T,seed):
    rng=np.random.default_rng(seed)
    A,b,E,Q,R,dt,tau,U,sx=plant(kind)
    n=len(A); road=kind=='road'; t=dt*np.arange(T)
    init=rng.uniform(-1,1,(B,n))*sx[:n]*(np.array([.78,.53,.42,.33,.32]) if road else [.38,.32,.5,.3])
    phase=rng.uniform(0,2*np.pi,(B,1))
    if road:
        demand=rng.uniform(.003,.010,(B,1))*np.sin(.70*t+phase)+.002*np.sin(1.42*t+.5*phase)
    else:
        demand=np.deg2rad(rng.uniform(2,7,(B,1)))*np.sign(np.sin(.55*t+phase))+.018*np.sin(1.35*t+phase)
    noise=rng.normal(size=(T,B,n))* (np.array([.009,.0015,.018,.004,.001]) if road else np.array([.0012,.002,.001,.001]))
    gust=np.exp(-((t-rng.uniform(2,5,(B,1)))/.44)**2)-.82*np.exp(-((t-rng.uniform(7,9,(B,1)))/.62)**2)
    gust*=rng.uniform(.55,1,(B,1))*rng.choice([-1,1],(B,1))*(1.9 if road else .12)
    factor=np.ones((B,3))
    if group=='nominal': noise*=0;gust*=0
    if group in ('shift','stress'):
        factor=rng.uniform([.82,.73,.77],[1.2,1.12,1.42],(B,3))
    if group=='stress': demand*=1.32;noise*=1.5;gust*=1.4
    return init,demand.T,noise,gust.T,factor

def deriv(kind,x,u,d,w,factor):
    a,l,h=factor.T
    if kind=='road':
        e,p,v,r,del_t=x.T; V=15*a
        # Smooth axle saturation with illustrative friction coefficient 0.76.
        lim=.76*1575*9.81
        Ff=lim*1.6/2.8; Fr=lim*1.2/2.8
        yf=Ff*np.tanh(38000*l*(del_t-np.arctan((v+1.2*r)/V))/Ff)
        yr=Fr*np.tanh(-66000*l*np.arctan((v-1.6*r)/V)/Fr)
        assert np.min(1-e*d)>.4
        return np.column_stack([V*np.sin(p)+v*np.cos(p),r-d*(V*np.cos(p)-v*np.sin(p))/(1-e*d),
                   (yf+yr)/1575-V*r+w,(1.2*yf-1.6*yr)/2875,np.clip((.105*u-del_t)/(.14*h),-.55,.55)])
    al,q,th,de=x.T
    return np.column_stack([-.313*al+q+.232*l*de,-56.7*.0139*a*al-.426*a*q+56.7*.0203*l*de+w-.8*q*abs(q),
                         q,np.clip((.18*u-de)/(.18*h),-.65,.65)])
