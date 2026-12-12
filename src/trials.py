from learn import *
def process(k,M,modeldata,data,b,tag,seed,method,rows,log):
    f=data['f'];v0=data['v'];c=data['c'];m=2**(b-1)-1
    zf=-f@M['U'];sel=np.max(abs(zf),1)>1
    a=zf[sel].clip(-1,1);e=zf[sel]-a;v0=v0[sel];f=f[sel];c=c[sel]
    if not len(f):return
    if method=='clip':t=a
    elif method=='ridge':
        C,s=quant(modeldata['ridge']);t=a+e@(C*s)
    elif method=='real':t=a+e@modeldata['real']
    else:t=a+e@(modeldata['C']*modeldata['scale'])
    inter=abs(c).sum(1)<m;steps=np.full((len(f),6),15)
    for it,z,y,_ in trajectory(M,f,t):
        if it not in [2,4,8,12]:continue
        cand,val=test(M,f,z,y,m);err=(cand!=c).any(1)
        if ((val>0)&err[:,None]).any():raise AssertionError((k,b,tag,seed,method,it))
        steps=np.where((steps==15)&(val>0),it,steps)
        if it==12:
            rows.append([k,b,tag,seed,method,len(sel),sum(sel),sum(inter),sum(err),sum(val[:,0]>0),sum((steps[:,0]<=12)&inter),sum((steps[:,2]<=12)&inter),sum((steps[:,1]<=12)&inter),sum((steps[:,4]<=12)&inter),sum((steps[:,0]<=12)&(steps[:,1]>12)),sum((steps[:,1]<=12)&(steps[:,0]>12)),sum(steps[:,0]<=12),sum(steps[:,1]<=12),sum(steps[:,2]<=12),sum(steps[:,3]<=12),sum(steps[:,4]<=12),sum(steps[:,5]<=12),sum(steps[:,0]<=2),sum(steps[:,0]<=4),sum(steps[:,0]<=8),sum(np.minimum(12,steps[:,0])),sum(abs(v0[:,:M['m']]).max(1)<1-1.e-8)])
    if tag=='loop' and method in ('hinge','clip','ridge'):
        log.append(pd.DataFrame(dict(kind=k,bits=b,seed=seed,method=method,id=np.flatnonzero(sel),interior=inter,step=steps[:,0],dual=steps[:,1],robust=steps[:,2],directdual=steps[:,4])))
def run():
    rows=[];episodes=[];log=[];frozen={}
    for k in ['road','air','pair']:
        file=res/(k+'_fit.npz');frozen[k]=sha256(file.read_bytes()).hexdigest()
    (res/'freeze.json').write_text(json.dumps(frozen,indent=2))
    for k in ['road','air','pair']:
        M=conf(k);M['interface']=move
        r=dict(np.load(res/(k+'_fit.npz')))
        for b in [2,3,4,5,8]:
            for seed in [660151,882097]:
                data=refloop(k,b,M,seed=seed)
                for method in ['clip','ridge','real','hinge']:process(k,M,r,data,b,'loop',seed,method,rows,log)
                for tag,a in [('standard',data),('play',refloop(k,b,M,seed=seed,nonlinear=True))]:
                    for i,(l,pk,du) in enumerate(zip(a['rms'],a['peak'],a['change'])):episodes.append([k,b,seed,tag,i,l,pk,du])
                if np.max(abs(data['X']))>10:raise ValueError('state exceeds assumed input range')
                if b==4 and seed==660151:np.savez_compressed(res/(k+'_hold.npz'),X=data['X'],f=data['f'],ref=data['c'],v=data['v'])
            print(k,b,flush=True)
        for U in [1.15,1.5,2.0]:
            rng=np.random.default_rng(763381)
            x=rng.uniform(-1,1,(4000,len(M['sx'])))*rng.uniform(.1,U,(4000,1))
            v=ref(M,x);f=x@M['F'].T;c=move(v[:,:M['m']],7,M['D'])
            for method in ['clip','ridge','real','hinge']:process(k,M,r,dict(f=f,c=c,v=v),4,'cloud'+str(U),763381,method,rows,log)
        pd.DataFrame(rows,columns='kind bits tag seed method all constrained interior wrong_raw12 fixed12 inner_pass inner_robust inner_gap inner_native extra lost passed gap robust native nativegap nativerobust early2 early4 early8 budget unsat'.split()).to_csv(res/'boxes.csv',index=False)
        pd.DataFrame(episodes,columns='kind bits seed tag id rms peak variation'.split()).to_csv(res/'episodes.csv',index=False)
    pd.concat(log).to_csv(res/'decisions.csv.gz',index=False,compression={'method':'gzip','mtime':0})
if __name__=='__main__':run()
