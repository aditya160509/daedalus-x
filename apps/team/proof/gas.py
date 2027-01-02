"""Thrust of an 8 g cartridge against what is left in it -> gas.json. Method: E. Tatsis, PiSim, IJIRE 7(6), 2026 (CC BY 4.0);
properties of carbon dioxide from CoolProp (MIT). Own code."""
import json, numpy as np, CoolProp as cp
S=cp.AbstractState('HEOS','CO2'); PA=101325.; A=np.pi*(1.01e-3)**2/4; G0=8.038889e-3
def out(gas,T=291.15,V=10.4e-6):
    S.update(cp.DmassT_INPUTS,gas/V,T); p0,h0,s0=S.p(),S.hmass(),S.smass(); q=S.Q()
    if not 0<=q<=1: q=1. if gas/V<467.6 else 0.  # one phase: all vapour, or all liquid
    def at(p):
        S.update(cp.PSmass_INPUTS,p,s0); u=np.sqrt(max(2*(h0-S.hmass()),0)); return S.rhomass()*u,u
    best=(0,0,PA)
    if p0>PA*1.001:
        lo,hi=PA,p0*.9999
        for _ in range(3):
            P=np.linspace(lo,hi,36); R=[]
            for p in P:
                try: R.append((*at(p),p))
                except ValueError: R.append((0,0,p))
            i=max(range(len(R)),key=lambda k:R[k][0]); best=R[i]; lo,hi=P[max(i-1,0)],P[min(i+1,35)]
    g,u,pe=best; return g*A,g*A*u+(pe-PA)*A,p0,q   # kg/s, N, Pa, share of vapour
def table(T=291.15,V=10.4e-6,n=150):
    m=np.r_[np.linspace(.02e-3,G0,n)]; return m,np.array([out(x,T,V) for x in m])
def run(tab,drag=.985,mrot=5.650e-3,car=49.26e-3,grade=2.25,L=20.,dt=2e-4):
    m,t=tab; m0=car+29.589e-3; R=m0*9.81*np.sin(np.arctan(grade/100)); x=v=s=0.; g=G0; H=[]
    f=lambda g:(np.interp(g,m,t[:,0],left=0),np.interp(g,m,t[:,1],left=0))
    def d(v,g):
        md,F=f(g); return (F-drag*(v/20)**2-R)/(m0-G0+g+mrot),-md
    while x<L:
        H.append((s,x,v,g,f(g)[1])); a,k=d(v,g); a2,k2=d(v+a*dt/2,g+k*dt/2); x1=x+dt*(v+a*dt/2); v+=a2*dt; g+=k2*dt
        if x1>=L: s+=dt*(L-x)/(x1-x); break
        x=x1; s+=dt
    return s,np.array(H)
if __name__=='__main__':
    T0=table(); t,H=run(T0); k=H[:,2].argmax()
    print(f'finish {t:.4f} s (paper 1.1936)  top {H[k,2]:.2f} m/s at {H[k,1]:.2f} m (22.67 at 6.57)  end {H[-1,2]:.2f} (15.41)  most thrust at {H[H[:,4].argmax(),1]:.2f} m (2.67)')
    for n,a,b,pa,pb in (('drag',dict(drag=.985*.9),dict(drag=.985*1.1),-27.63,28.76),('turning mass',dict(mrot=5.085e-3),dict(mrot=6.215e-3),-5.09,5.10),('1 gram',dict(car=48.26e-3),dict(car=50.26e-3),-9.10,9.11),('rolling',dict(grade=2.025),dict(grade=2.475),-.67,.67)):
        print(f'{n}: {1e3*(run(T0,**a)[0]-t):+.2f} {1e3*(run(T0,**b)[0]-t):+.2f} ms (paper {pa:+} {pb:+})')
    hot,cold=table(292.15),table(290.15); print(f'1 degree: {1e3*(run(cold)[0]-t):+.2f} {1e3*(run(hot)[0]-t):+.2f} (paper +11.02 -10.79)')
    json.dump({'gas':[round(float(x*1e3),5) for x in T0[0]],'flow':[round(float(x*1e3),4) for x in T0[1][:,0]],'push':[round(float(x),5) for x in T0[1][:,1]],'vapour':[round(float(x),4) for x in T0[1][:,3]]},open('gas.json','w'))
