from learn import *
import subprocess
def long(k,n,x,cap=.07):
    M=prepare(model(k,n));H=M['H'];I=np.eye(n);U=np.linalg.inv(H);W=.5*(U+U.T)+I*2**-23
    # Residual test. The l2 norm of (I-HW) is bounded by the infinity norm times sqrt(n).
    from flint import arb_mat,ctx
    ctx.prec=120
    a=arb_mat(I.tolist())-arb_mat(H.tolist())*(arb_mat(W.tolist())-arb_mat((I*2**-23).tolist()))
    e=max(float(sum(abs(a[i,j]) for j in range(n)).upper()) for i in range(n))
    assert 2*e*np.sqrt(n)/M['k']<2**-23
    G=M['lane']/cap;d=x@M['den'].T/cap
    r=.4
    M.update(U=U,W=W,D=np.eye(1),G=G,rho=r,K=np.linalg.inv(H+r*(I+G.T@G)))
    return M,d
def write(k,n,seed=782113,B=1600,design=False):
    if n==16:
        M=conf(k)
        if design:x=clouds(k,B*3,seed)
        else:x=np.load(res/(k+'_hold.npz'))['X']
        d=np.zeros((len(x),len(M['H'])));M['G']=np.zeros_like(M['H'])
    else:
        rng=np.random.default_rng(seed)
        x=rng.uniform(-1,1,(B*9,7))*[.56,.35,.9,.45,.9,.9,.9]
        M,d=long(k,n,x)
    f=x@M['F'].T;z=-f@M['U']
    if n==16:ok=np.max(abs(z),1)>1
    else:ok=(np.max(abs(d),1)<.996)&((np.max(abs(z),1)>1)|(np.max(abs(d+z@M['G'].T),1)>1))
    ids=np.flatnonzero(ok)[:B]
    if n==16 and not design:ids=np.flatnonzero(ok)
    f=f[ids].copy();d=d[ids].copy();p=M['m'];dim=len(M['H'])
    assert len(f)>80 and np.max(abs(f))<=4096 and np.max(abs(M['G']))<=16
    assert np.max(abs(M['H']))<=16 and np.max(abs(M['W']))<=16 and np.max(abs(M['W']).sum(1))<=32
    if n==16:
        R=np.load(res/(k+'_fit.npz'));C=R['C'];s=R['scale']
    else:C=np.zeros_like(M['H'],dtype='i1');s=np.zeros(dim)
    assert np.min(np.linalg.eigvalsh(M['W']))>1e-4
    D=np.eye(2);D[:p,:p]=M['D']
    with open(res/'input.bin','wb') as out:
        np.array([dim,p,len(f),int(n>16)],dtype='i4').tofile(out)
        for obj in [M['rho'],M['H'],M['K'],M['U'],M['W'],M['G'],D,s,f,d]:np.array(obj,dtype='d').tofile(out)
        C.tofile(out)
    print(k,n,len(f),abs(f).max(),flush=True)
    return ids
def run(file='native'):
    tables=[]
    for k,n in [('road',16),('air',16),('pair',16),('air',32),('air',64),('air',128)]:
        ids=write(k,n,B=512)
        subprocess.run([src.parent/'native'/'core',res/'input.bin',res/'output.csv'],check=True)
        a=pd.read_csv(res/'output.csv');a['kind']=k;a['N']=n;a['query']=ids[a['index']]
        print(a.groupby('mode').agg({'iterations':'mean','step':lambda t:(t>0).mean(),'ns':'median','stateactive':'mean','code':lambda x:sum(x==-999)}),flush=True)
        print('differences',sum(a.code!=a.reference),flush=True)
        if n==16:
            d=np.load(res/(k+'_hold.npz'));c=d['ref'][ids]
            known=c[:,0] if k!='pair' else (c[:,0]+8)*100+c[:,1]+8
            assert np.array_equal(a.reference.values,known[a['index'].values])
        tables.append(a)
        pd.concat(tables).to_csv(res/(file+'.csv.gz'),compression={'method':'gzip','mtime':0},index=False)
    (res/'input.bin').unlink();(res/'output.csv').unlink()
if __name__=='__main__':
    import sys
    run(*sys.argv[1:])
