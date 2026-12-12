"""Reconstruct the archived cold sample used for comparing hardware revisions."""
from learn import *
M=conf('road');M['interface']=move
refdata=refloop('road',4,M,seed=71021)
f=refdata['f']
v=list(trajectory(M,f,np.zeros_like(f)))[-1][1]
target=res/'road_4_log.npz'
if target.is_file():
    r=np.load(target)
    for k,Y in [('f',f),('z',v),('ref',refdata['c'])]:
        print(k,np.max(abs(r[k]-Y)))
        assert np.allclose(Y,r[k],atol=2e-10,rtol=0)
np.savez_compressed(target,f=f,z=v,ref=refdata['c'])
