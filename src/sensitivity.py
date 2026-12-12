"""Follow-up sensitivity analysis. All budgets use the same new paired episodes."""
from stress import *
frames=[]
for s in (744259,901627,895571,130253):
    for tag,a in [('original',2.),('gov',2.),('gov',1.8),('gov',1.6)]:
        d=simulate(512,s,tag,a)[0]
        d['budget']=a
        frames.append(d)
        print(s,tag,a,d.exc.sum(),d.peak.max(),flush=True)
d=pd.concat(frames); d.to_csv(res/'followup.csv',index=False)
print(d.groupby(['tag','budget']).agg(dict(exc='sum',peak='max',speed='mean',initial_reduction='mean',rms='mean')))
