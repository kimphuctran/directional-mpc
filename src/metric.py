from main import *
from flint import fmpq as Qq, fmpq_mat
def rat(A):
    return fmpq_mat([[Qq(*float(a).as_integer_ratio()) for a in b] for b in A])
def pos(A):
    a=[[A[i,j] for j in range(A.ncols())] for i in range(A.nrows())]
    while a:
        assert a[0][0]>0
        a=[[a[i][j]-a[i][0]*a[0][j]/a[0][0] for j in range(1,len(a))] for i in range(1,len(a))]
def metrics(M):
    H=M['H'];I=np.eye(len(H));d=np.sqrt(H.diagonal())
    l=np.linalg.eigvalsh(H/d[:,None]/d)[0]*.9999
    W=np.linalg.inv(H)
    jobs={'iso':I/M['k'],'jac':np.diag(1/(l*H.diagonal())),'full':.5*(W+W.T)+2**-31*I}
    for V in jobs.values():
        u=rat(V);pos(u);pos(u*rat(H)*u-u)
    return jobs,l
