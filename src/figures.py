"""Vector figures. Only the two-dimensional example is analytic."""
from pathlib import Path
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
base=Path(__file__).resolve().parents[1]
def data(s):return pd.read_csv(base/'results'/s)
ink='#18344C';teal='#00756F';red='#B7462E';gray='#62778C';gold='#A56908'
plt.rcParams.update({'font.size':9.2,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'axes.titleweight':'bold','axes.titlelocation':'left','axes.titlecolor':ink,'axes.labelcolor':ink,'text.color':ink,'xtick.color':ink,'ytick.color':ink,'pdf.fonttype':42,'legend.frameon':False,'legend.fontsize':8.6,'axes.axisbelow':True})
def axes(n=2,h=2.5):
    fig,ax=plt.subplots(1,n,figsize=(7.35,h),layout='constrained')
    for a in ax:a.grid(axis='y',color='#DBE5EB',lw=.6);a.tick_params(length=0)
    return fig,ax
def save(f,name):f.savefig(base/'article'/(name+'.pdf'),bbox_inches='tight',pad_inches=.05);plt.close(f)
f,ax=axes(2,2.38)
for i,a in enumerate(ax):
    a.set_aspect('equal')
    for x,r,col in [(0,.25,red),(2,np.sqrt(16.25)/2,teal)]:
        a.add_patch(Circle((x,-.25),r,facecolor=col+'1a',edgecolor=col,lw=1.6))
    a.axvline(-1/14,ls='--',color=ink,lw=1.3);a.scatter([0],[0],s=22,color=ink,zorder=3)
    a.set_xlim(-.36,.5);a.set_ylim(-.6,.1);a.set_xlabel('First error');a.set_xticks([-.3,0,.2,.4]);a.set_yticks([-.5,-.25,0])
    a.set_ylabel('Second error')
ax[0].set_title('a   Same witness, two bounds')
ax[0].text(-.09,-.24,'retained',ha='right',color=red,fontsize=8)
ax[0].text(.25,-.36,'deleted',ha='left',color=teal,fontsize=8)
ax[0].text(-.09,.046,'bisector',ha='right',fontsize=8)
a=ax[1];a.cla();a.set_aspect('auto');a.grid(axis='y',color='#DBE5EB');a.set_title('b   Support towards the rival')
u=np.linspace(0,4.2,400);q=u-4
a.plot(u,(q+np.hypot(q,.5))/2,color=teal,lw=2);a.axhline(1/14,ls='--',color=ink);a.text(.4,.084,'threshold 1/14',fontsize=8)
a.scatter([0,4],[(np.sqrt(16.25)-4)/2,.25],c=[teal,red],zorder=4)
a.set_xlabel('First upper-bound multiplier');a.set_ylabel('Directional support');a.set_ylim(0,.39)
save(f,'bisector')
d=data('rate.csv').query("group=='fresh'")
f,ax=axes(2,2.56)
for i,a in enumerate(ax):
    for j,(m,col,l,mk) in enumerate([('full_cd',teal,'Delete + three sweeps','o'),('full_drop',gold,'Delete only','d'),('full_shared',ink,'Original multiplier','s'),('optim_gap',red,'Tuned gap','^')]):
        v=d[(d.memory==i*6)&(d.method==m)].groupby('step').passed.sum()/240.
        a.plot(v.index,v.values,marker=mk,color=col,label=l,lw=1.75,ms=4,ls='--' if j%2 else '-')
    a.set(ylim=(-3,100),xticks=[10,20,40],xlabel='Iterations');a.set_title(['a   Plain ADMM','b   With Anderson acceleration'][i])
ax[0].legend(loc='upper left',borderaxespad=.12);ax[0].set_ylabel('Certified commands (%)')
save(f,'rate')
f,ax=axes(2,2.42);d=data('boxes.csv').query("method=='hinge'")
for k,col,l,mk in [('road',teal,'Steering','o'),('air',ink,'Pitch','s'),('pair',red,'Steering + yaw','^')]:
    a=d.query("kind==@k and tag=='loop' and bits<8").sum(numeric_only=True)
    b=d.query("kind==@k and tag!='loop'")
    ax[0].plot([2,4,8,12],a[['early2','early4','early8','passed']]*100/a.constrained,color=col,label=l,marker=mk,lw=1.9)
    ax[1].plot([1.15,1.5,2],100*b.passed/b.constrained,label=l,marker=mk,color=col,lw=1.9)
ax[0].set(xticks=[2,4,8,12],xlabel='Iteration',ylim=(0,106),ylabel='Certified commands (%)')
ax[0].set_title('a   Closed-loop replay, 2–5 bits');ax[0].legend(loc='lower right')
ax[1].set(xticks=[1.15,1.5,2],xlabel='Upper scale of sampling distribution',ylim=(0,106))
ax[1].set_title('b   Independent states, 4 bits')
save(f,'learning')
f,ax=axes(2,2.42);d=data('repeat.csv.gz')
for a,(k,N,t) in zip(ax,[('road',16,'a   Steering, 16 steps'),('air',64,'b   Pitch, 64 hard state bounds')]):
    for i,c,l in [(0,ink,'DAQP'),(1,red,'Fixed 12'),(2,teal,'Adaptive')]:
        v=np.sort(d.query('kind==@k and N==@N and mode==@i').ns.to_numpy())/1000
        a.step(v,np.arange(1,len(v)+1)/len(v),color=c,label=l,lw=1.7)
    a.set(xscale='log',ylim=(0,1.04),xlabel='Elapsed time (microseconds)',xlim=(.25,10) if N==16 else (20,1500))
    a.set_title(t);a.legend(loc='lower right')
ax[0].set_ylabel('Empirical cumulative probability')
save(f,'time')
f,ax=axes(2,2.44);d=np.load(base/'results'/'governor_traces.npz')
for a,seed,s in zip(ax,[951113,911301],['a','b']):
    for t,col,l in [('original',ink,'Base'),('yaw',red,'Mixed + yaw'),('gov',teal,'Governor')]:
        a.plot(np.arange(160)*.08,d[f'e{seed}_{t}'],color=col,label=l,lw=1.7)
    a.axhspan(-1.75,1.75,color=teal,alpha=.09);a.axhline(1.75,lw=.7,color=gray,ls='--');a.axhline(-1.75,lw=.7,color=gray,ls='--')
    a.set_title(s+'   Test batch '+str(seed));a.set_xlabel('Time (s)');a.set_xlim(0,12.8)
ax[0].set_ylabel('Lateral error (m)');ax[1].legend(loc='best')
save(f,'paths')
f,ax=axes(2,2.52)
d=data('blocks_repeat.csv.gz');z=d.query('mode==2 and fold==0 and stateactive>0')
y=data('matched.csv.gz').query('mode==2 and fold==0 and stateactive>0')
for lab,arr,col,mk in [('Lift + deletion',z.groupby('N').step.mean(),teal,'o'),('Lift',z.groupby('N').normal.mean(),ink,'^'),('ADMM',y.groupby('N').step.apply(lambda a:(a>0).mean()),red,'s')]:
    ax[0].plot([0,1,2],arr*100,lw=2,marker=mk,color=col,label=lab)
ax[0].legend(loc='center left',ncol=1);ax[0].set_ylabel('Certified commands (%)');ax[0].set_ylim(-5,100)
for i,(l,q,c) in enumerate([('Median',.5,teal),('99th percentile',.99,red)]):
    arr=d.groupby(['N','mode']).ns.quantile(q).unstack()
    ax[1].bar(np.arange(3)+.36*(i-.5),arr[2]/arr[0],.33,color=c,label=l)
ax[1].axhline(1,lw=1,color=ink,ls='--');ax[1].legend(loc='upper right',ncol=2);ax[1].set_ylim(0,1.42)
ax[1].set_ylabel('Time relative to direct DAQP')
for i,t in enumerate(['a   Active state constraints','b   Latency with fallback']):
    ax[i].set_title(t);ax[i].set_xticks([0,1,2],labels=['32','64','128']);ax[i].set_xlabel('Horizon')
save(f,'blocking')
