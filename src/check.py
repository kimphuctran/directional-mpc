"""Integrity checks on the numerical study. No compilation or data generation."""
import numpy as np,pandas as pd,json,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[1]/'results'
def tab(name):
    p=R/(name+'.csv')
    return pd.read_csv(p if p.is_file() else R/(name+'.csv.gz'))
def check():
    for k,v in json.loads((R/'freeze.json').read_text()).items():
        assert hashlib.sha256((R/(k+'_fit.npz')).read_bytes()).hexdigest()==v
    b=tab('interval_box')
    assert b.references.sum()==288000 and b.early.sum()==26585
    bx=tab('boxes').query('method=="hinge" and tag=="loop"')
    assert sum(bx.passed)==b.early.sum()
    assert bx.query('bits<8').groupby('kind').passed.sum().to_dict()==dict(road=3597,air=14541,pair=3689)
    assert tab('reference_check').pass0.sum()==288000
    d=tab('explanations');assert d.groupby(['kind','index']).ngroups==2860
    assert np.allclose(d.separation+d['shift']-d.half_radius-d.guard,d.margin,atol=1e-10)
    assert np.allclose(d.groupby(['kind','index']).margin.transform('min'),d.minimum,atol=1e-10)
    a=tab('rate').query('group=="fresh" and memory==6 and step==40')
    assert not a.errors.any()
    x=a.groupby('method').sum(numeric_only=True)
    assert list(x.loc[['full_shared','full_drop','full_cd','optim_gap'],'passed'])==[8980,20372,20574,7852]
    assert x.loc['full_cd','nonkkt']==20141 and x.loc['full_cd','plan_far']==16270
    assert json.loads((R/'exact_tie.json').read_text())['ref']==64
    for tag in ['native','repeat','matched']:
        d=tab(tag);assert (d.code==d.reference).all() and (d.code!=-999).all()
    assert tab('long_check').verified.sum()==1536
    for tag in ['blocks','blocks_repeat']:
        d=tab(tag);u=d.query('mode==2 and fold==0')
        assert len(u)==6144 and (u.raw!=u.reference).sum()==5 and not ((u.raw!=u.reference)&(u.step>0)).any()
        assert (d.query('mode!=1').code==d.query('mode!=1').reference).all()
        assert u.groupby('N').step.sum().tolist()==[1521,1737,1860]
        assert u[u.stateactive>0].groupby('N').step.sum().tolist()==[1000,1171,1281]
        assert u.groupby('N').normal.sum().tolist()==[237,983,1220]
        assert u.groupby('N').gap.sum().tolist()==[54,815,1128]
        assert ((u.step>0)&(u.plan_diff>1e-4)).sum()==5110
        print(tag,'median microseconds by horizon and method')
        print((d.groupby(['N','mode']).ns.median().unstack()/1000).round(3))
    au=tab('block_check')
    assert (au.reference>0).sum()==6144 and (au.lift>0).sum()==5118
    u=tab('matched').query('mode==2 and fold==0 and stateactive>0')
    assert (u.step>0).groupby(u.N).sum().tolist()==[35,32,30]
    g=tab('governor').query('split=="test"')
    assert g.groupby('tag').exc.sum().to_dict()==dict(original=52,mixed=52,yaw=70,gov=1,both=1)
    assert tab('followup').groupby(['tag','budget']).exc.sum().tolist()==[0,0,1,105]
    r=tab('roadset');assert abs(r.error).max()<.125 and abs(r.proxy).max()<1.403
    assert tab('tyres').query('level=="low" and tag=="circle"').depart.sum()==3
    if (R/'rtl.csv').is_file() or (R/'ecp5.json').is_file():
        t=tab('rtl');assert len(t)==687 and t.iloc[:516].accepted.sum()==275 and (t.clocks==290).all()
        assert not (t.reference.notna()&(t.candidate!=t.reference)&(t.accepted==1)).any()
        assert list(json.loads((R/'ecp5.json').read_text())['fmax'].values())[0]['achieved']>10
        print('Hardware checks passed.')
    else:
        print('Hardware checks skipped. Run bash reproduce.sh hardware to include them.')
    print('Numerical count and agreement checks passed.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run Python without -O so the numerical assertions are active.')
    if not (R / 'freeze.json').exists():
        raise SystemExit('No study results found. Run bash reproduce.sh study first.')
    check()
