"""Physical units are SI, with radians. Input is a dimensionless demand in [-1,1]."""
import numpy as np
from scipy.linalg import expm, solve_discrete_are, block_diag
def plant(kind,scale=(1.,1.,1.)):
    q,l,h=scale
    if kind=='road':
        V=15*q; m=1575; I=2875; lf=1.2; lr=1.6; Cf=38000*l; Cr=66000*l
        dt=.08; tau=.14*h; umax=.105
        A=np.array([[0,V,1,0,0],[0,0,0,1,0],[0,0,-(Cf+Cr)/m/V,-V-(lf*Cf-lr*Cr)/m/V,Cf/m],
        [0,0,-(lf*Cf-lr*Cr)/I/V,-(lf**2*Cf+lr**2*Cr)/I/V,lf*Cf/I],
        [0,0,0,0,-1/tau]])
        # curvature, additive lateral acceleration
        E=np.array([[0,0],[-V,0],[0,1],[0,0],[0,0]])
        Q=np.diag([8,95,.45,1.3,1.]); R=.21
        scale_x=np.array([1.2,.09,.65,.45,.095,.009])
    else:
        dt=.12; tau=.18*h; umax=.18
        # physical pitch rate, not the scaled CTMS q
        A=np.array([[-.313,1,0,.232*l],[-56.7*.0139*q,-.426*q,0,56.7*.0203*l],
                    [0,1,0,0],[0,0,0,-1/tau]])
        # imposed pitch acceleration and angle-of-attack disturbance
        E=np.array([[0,1],[1,0],[0,0],[0,0]])
        Q=np.diag([4,18,200,1]); R=.10
        scale_x=np.array([.10,.17,.16,.16,.20,.20,.20])
    B=np.eye(len(A))[:,-1:]*(umax/tau)
    M=np.column_stack([A,B,E])
    M=expm(np.vstack([M,np.zeros((3,M.shape[1]))])*dt)[:-3]
    return M[:,:-3],M[:,-3],M[:,-2:],Q,R,dt,tau,umax,scale_x

