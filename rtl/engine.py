"""Fixed-point scalar box verifier. Host supplies a plan and costs. The verifier derives the code.
16 consecutive load cycles (valid may stall during load), 256 MAC + 16 norm
cycles, two comparison cycles. Done is asserted for one cycle. Synchronise
using the load-ready output. Only present rounded data with verified range.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from main import *
from amaranth import Elaboratable, Module, signed, Signal, Array, Const, Cat, Mux
from amaranth.back import verilog
from amaranth.sim import Simulator
root=Path(__file__).parent.resolve()
Z=1<<16;Q=1<<20;E=(9+512)*Z;m=7
class BoxGate(Elaboratable):
    def __init__(self,H):
        self.H=H
        self.z=Signal(signed(18));self.f=Signal(signed(32));self.j=Signal(signed(5))
        self.valid=Signal();self.ready=Signal();self.done=Signal();self.accept=Signal()
        self.io=[self.z,self.f,self.j,self.valid,self.ready,self.done,self.accept]
    def elaborate(self,platform):
        M=Module()
        h=Array(Const(int(x),signed(26)) for x in self.H.ravel())
        z=Array(Signal(signed(18),name=f'z{i}') for i in range(16))
        f=Array(Signal(signed(32),name=f'f{i}') for i in range(16))
        i=Signal(4);k=Signal(4);j=Signal(signed(5))
        legal=Signal();acc=Signal(signed(56));r=Signal(signed(56));r0=Signal(signed(56))
        ab=Signal(57);rad=Signal(120);lower=Signal(signed(66));passed=Signal()
        # -g is the chosen normal only on a compatible box face.
        M.d.comb += [
          r.eq(Mux(((z[i]==Z)&(acc<0))|((z[i]==-Z)&(acc>0)),0,acc)),
          ab.eq(Mux(r<0,-r,r)+E)]
        M.d.sync += [self.done.eq(0),self.accept.eq(0)]
        with M.FSM() as fsm:
            with M.State('LOAD'):
                M.d.comb += self.ready.eq(1)
                with M.If(self.valid):
                    M.d.sync += [z[i].eq(self.z),f[i].eq(self.f),i.eq(i+1),
                        legal.eq(((i==0)|legal)&(self.z>=-Z)&(self.z<=Z))]
                    with M.If(i==15):
                        M.d.sync += [j.eq((7*z[0]+(Z//2))>>16),k.eq(0),rad.eq(0),acc.eq(f[0]*Z)]
                        M.next='MAC'
            with M.State('MAC'):
                M.d.sync += [acc.eq(acc+h[Cat(k,i)]*z[k]),k.eq(k+1)]
                with M.If(k==15):M.next='NORM'
            with M.State('NORM'):
                M.d.sync += [rad.eq(rad+ab*ab),i.eq(i+1)]
                with M.If(i==0):M.d.sync += r0.eq(r)
                with M.If(i==15):M.next='LEFT'
                with M.Else():
                    M.d.sync += acc.eq(f[(i+1)[:4]]*Z)
                    M.next='MAC'
            for side,x in [('LEFT',-1),('RIGHT',1)]:
                with M.State(side):
                    M.d.comb += lower.eq((1+2*x*j)*Q*Z-2*x*m*z[0]*Q+8*m*x*r0-8*m*E)
                    ok=(j==x*m)|((lower>0)&((lower*lower).as_unsigned()>(8*m)**2*rad))
                    if x<0:
                        M.d.sync += passed.eq(legal&(j>=-m)&(j<=m)&ok)
                        M.next='RIGHT'
                    else:
                        M.d.sync += [self.done.eq(1),self.accept.eq(passed&ok)]
                        M.next='LOAD'
        M.d.comb += self.j.eq(j)
        return M

def reference(H,F,d,j):
    if max(abs(x) for x in d)>Z or abs(j)>m:return False
    r=[]
    for a,b,v in zip(H,F,d):
        h=sum(x*y for x,y in zip(a,d))+b*Z
        r.append(0 if abs(v)==Z and h*v<0 else h)
    rad=sum((abs(x)+E)**2 for x in r)
    for x in (-1,1):
        if j==x*m:continue
        L=(1+2*x*j)*Q*Z-2*x*m*d[0]*Q+8*m*x*r[0]-8*m*E
        if L<=0 or L*L<=(8*m)**2*rad:return False
    return True

def run():
    M=prepare(model('road',16));H=np.rint(M['H']*Q).astype('i8')
    assert abs(H).max()<(1<<25) and np.max(abs(H-M['H']*Q))<=.5
    R=np.load(res/'road_4_log.npz');mask=(abs(R['f']@np.linalg.inv(M['H']))>1).any(1)
    ids=np.flatnonzero(mask)
    F=R['f'][ids];A=np.rint(F*Q).astype('i8')
    assert abs(A).max()<(1<<31) and np.max(abs(A-F*Q))<=.5
    d=np.rint(R['z'][ids]*Z).astype('i8');j=nearest(d[:,:1]/Z,m).ravel()
    cases=[(list(map(int,u)),list(map(int,v)),int(c)) for u,v,c in zip(A,d,j)]
    rng=np.random.default_rng(72631)
    for i in range(96):
        cases.append((rng.integers(-2**31,2**31,16).tolist(),rng.integers(-Z,Z+1,16).tolist(),int(rng.integers(-7,8))))
    for a in [-2**31,2**31-1,0]:
        for z in [-Z-1,-Z,0,Z,Z+1]:
            for r in [-Z,-Z//2,0,Z//2,Z]:cases.append(([a]*16,[z]+[r]*15,0))
    H0=H.tolist();dut=BoxGate(H)
    (root/'box_gate.v').write_text(verilog.convert(dut,name='box_gate',ports=dut.io,emit_src=False))
    sim=Simulator(dut);sim.add_clock(1e-6)
    async def bench(ctx):
        records=[]
        for t,(F,d,j) in enumerate(cases):
            ctx.set(dut.valid,1);j=(7*d[0]+Z//2)//Z
            for x,y in zip(F,d):
                assert ctx.get(dut.ready)==1
                ctx.set(dut.f,x);ctx.set(dut.z,y);await ctx.tick()
            ctx.set(dut.valid,0)
            for clocks in range(1,280):
                await ctx.tick()
                if ctx.get(dut.done):break
            assert clocks==274 and ctx.get(dut.done)
            ans=ctx.get(dut.accept)
            assert ctx.get(dut.j)==j
            assert ans==reference(H0,F,d,j),(t,ans)
            true=int(R['ref'][ids[t],0]) if t<len(ids) else None
            if ans and true is not None:assert true==j
            records.append([t,ids[t] if t<len(ids) else -1,ans,j,true,clocks+16])
        out=pd.DataFrame(records,columns='test query accepted candidate reference clocks'.split())
        out.to_csv(res/'rtl.csv',index=False)
        print(len(ids),int(out.iloc[:len(ids)].accepted.sum()),len(cases),out.clocks.unique())
    sim.add_testbench(bench);sim.run()
if __name__=='__main__':run()
