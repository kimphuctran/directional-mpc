from metric import *
def certify_tie(H,f,G,y,prev,step,case,ref):
    n=len(f); rows=np.flatnonzero(abs(y)>1.e-7);J=G[rows]
    l=Qq(1,2);p=Qq(round(127*prev),127);assert step==.5
    b=[int(np.sign(y[j]))*(1 if j<n else l)+(p if j==n else 0) for j in rows]
    K=rat(np.block([[H,J.T],[J,np.zeros((len(J),len(J)))]]))
    rhs=fmpq_mat([[Qq(*float(-a).as_integer_ratio())] for a in f]+[[a] for a in b])
    x=K.solve(rhs);assert K*x==rhs
    assert all(abs(x[i,0])<=1 and abs(x[i,0]-(x[i-1,0] if i>0 else p))<=l for i in range(n))
    assert all(int(np.sign(y[j]))*x[n+i,0]>0 for i,j in enumerate(rows))
    assert x[0,0]==l and ref==64 and abs(Qq(64,127)-p)<=l and abs(Qq(63,127)-p)<=l
    (res/'exact_tie.json').write_text(json.dumps(dict(id=int(case),first=str(x[0,0]),active=rows.tolist(),KKT=[str(x[i,0]) for i in range(x.nrows())],ref=int(ref)),indent=2))
