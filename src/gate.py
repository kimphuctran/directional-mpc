from polish import *
import ctypes as ct
lib=ct.CDLL(str(src/'kernel.so'));lib.columns.restype=None;lib.gate.restype=ct.c_int
def ptr(a):
    assert a.flags.c_contiguous
    return ct.c_void_p(a.ctypes.data)
def positive(A,lower=0):
    from fractions import Fraction as F
    assert np.array_equal(A,A.T)
    S=[[F(float(r))-(lower if i==j else 0) for i,r in enumerate(row)] for j,row in enumerate(A)]
    while S:
        assert S[0][0]>0
        S=[[S[i][j]-S[i][0]*S[0][j]/S[0][0] for j in range(1,len(S))] for i in range(1,len(S))]
def prepare(M):
    keys=['A','B','Q','P','R','H']
    for k in keys:M[k]=np.ascontiguousarray(M[k],dtype='d')
    n=len(M['H']);a=len(M['A']);m=M['m']
    assert n<=512 and m in (1,2) and n==m*M['N'] and a<=6
    M['eps']=np.zeros(n)
    lib.columns(M['N'],a,m,*[ptr(M[k]) for k in keys],ptr(M['eps']))
    assert M['eps'].max()<1e-5 and (M['H']==M['H'].T).all()
    M['k']={'road':.20,'air':.09,'pair':.07}[M['kind']]
    # PSD of the starting and terminal weights and lambda_min(R) independently checked.
    assert M['k']+M['eps'].max()<np.linalg.eigvalsh(M['R'])[0]-.0001
    from fractions import Fraction
    positive(M['Q']);positive(M['P']);positive(M['R'],Fraction(M['k'])+Fraction(float(M['eps'].max())))
    # Absolute budget for direct dot products with rounded witnesses.
    upper=np.exp2(np.frexp(np.maximum(np.max(abs(M['H']),axis=1),1.))[1]).astype('d')
    assert (upper>=np.max(abs(M['H']),axis=1)).all() and (upper<=2**30).all()
    M['doterr']=upper*(8*n*(n+1)*2.**-53)
    return M
def witness(M,f,v,y,prev,h,m,style='snap',power=27):
    # Rational feasible witness, fixed denominator divisible by 4 and m.
    L=m*4*2**power
    assert (L*2)<2**53
    pw=np.rint(prev*L).astype('i8');D=0 if h is None else int(round(h*L))
    d=np.rint(np.clip(v,-1,1)*L).astype('i8')
    if h is not None:
        p=pw
        for i in range(d.shape[1]):
            p=d[:,i]=np.clip(d[:,i],np.maximum(-L,p-D),np.minimum(L,p+D))
    zz=d/L
    if h is None:
        # Keep an explicit boundary normal. Interior entries have zero normal.
        raw=-(zz@M['H']+f)
        y=np.where(((d==L)&(raw>0))|((d==-L)&(raw<0)),raw,0)
    if style=='null':y=np.zeros_like(y)
    c=nearest(zz[:,:M['m']],m)
    if h is not None:
        jp=np.rint(prev*m).astype('i8');step=D*m//L
        c[:,0]=np.clip(c[:,0],jp-step,jp+step)
        assert np.all(pw*m==jp*L)
    return [np.ascontiguousarray(x,dtype=dt) for x,dt in zip([f,d,y,c,pw],['d','i8','d','i4','i8'])]+[D,L,m]
def check(M,W,mode=0):
    F,d,Y,c,p,D,L,m=W;n=len(F)
    assert d.shape==F.shape and F.shape[1]==len(M['H']) and c.shape==(n,M['m']) and Y.shape==(n,d.shape[1]*(1+int(D>0))) and len(p)==n
    out=np.empty((n,4))
    status=lib.gate(n,M['N'],len(M['A']),M['m'],*[ptr(M[k]) for k in ('A','B','Q','P','R',('doterr' if mode==2 else 'eps'),'H')],*[ptr(a) for a in W[:5]],ct.c_int64(D),ct.c_int64(L),m,ct.c_double(M['k']),mode,ptr(out))
    if status:raise ArithmeticError(status)
    return out
