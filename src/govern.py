from stress import *
frames=[]
for b in [2.,1.8,1.6]:
    for s,B in [(58103,256),(119319,512)]:
        d=simulate(B,s,'gov',b)[0];d['budget']=b;d['split']='design';frames.append(d)
        print(b,s,d.exc.sum(),d.peak.max(),d.speed.mean(),flush=True)
design=pd.concat(frames)
v=design.groupby('budget').exc.sum()
selected=max(v[v==0].index) if (v==0).any() else 1.6
print('Locked',selected,flush=True)
keep={}
for s in [951113,911301]:
    for tag in ['original','mixed','yaw','gov','both']:
        d,e,V=simulate(512,s,tag,selected);d['budget']=selected;d['split']='test';frames.append(d)
        print(selected,s,tag,d.exc.sum(),d.peak.max(),d.speed.mean(),flush=True)
        if tag=='original':idx=d.peak.argmax()
        keep[f'v{s}_{tag}']=V[idx];keep[f'e{s}_{tag}']=e[idx]
pd.concat(frames).to_csv(res/'governor.csv',index=False)
np.savez(res/'governor_traces.npz',**keep)
