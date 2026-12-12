from learn import *
auditlib=ct.CDLL(str(src/'box_audit.so'))
def verify(M,f,z,c,m):
    D=np.eye(2);p=M['m'];D[:p,:p]=M['D']
    a=[M['H'],M['W'],D,np.ascontiguousarray(f),np.ascontiguousarray(z),np.ascontiguousarray(c,dtype='i4')]
    b=auditlib.verify_boxes(z.shape[1],p,len(z),m,*map(ptr,a))
    assert b==0,(M['kind'],m,len(z),b)
def run():
    rows=[]
    for k in ['road','air','pair']:
        M=conf(k);M['interface']=move
        r=np.load(res/(k+'_fit.npz'))
        for b in [2,3,4,5,8]:
            m=2**(b-1)-1
            for seed in [660151,882097]:
                data=refloop(k,b,M,seed=seed);f=data['f'];v=data['v'];x=v.clip(-1,1)
                z=np.where(abs(x)>1-1.e-9,np.sign(x),x);c=data['c'];verify(M,f,z,c,m)
                u=-f@M['U'];sel=np.max(abs(u),1)>1
                a=u[sel].clip(-1,1);t=a+(u[sel]-a)@(r['C']*r['scale'])
                seen=np.zeros(len(t),bool);raw=f[sel]
                for it,w,y,_ in trajectory(M,raw,t):
                    if it not in [2,4,8,12]:continue
                    cand,val=test(M,raw,w,y,m);take=(val[:,0]>0)&~seen
                    assert (cand[take]==c[sel][take]).all()
                    if np.any(take):verify(M,raw[take],w[take],cand[take],m)
                    seen|=take
                rows.append([k,b,seed,len(x),sum(seen)])
                print(rows[-1],flush=True)
    pd.DataFrame(rows,columns=['kind','bits','seed','references','early']).to_csv(res/'interval_box.csv',index=False)
if __name__=='__main__':run()
