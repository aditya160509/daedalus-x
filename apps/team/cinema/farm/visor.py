"""RallyBench's rain solver on our visor: no wiper, our speed. Keeps what bends light: slope and thickness, small."""
import sys,os,time; A='ref/rallybench/assets'; sys.path.insert(0,os.path.abspath(A)); sys.argv=sys.argv[:1]+sys.argv[1:]
import numpy as np, rain_sim as R
from scipy.ndimage import zoom,gaussian_filter
N=int(sys.argv[1]); dx=float(sys.argv[2]); t0=time.time()
r=R.Rain(dx=dx,rate=2600.0,dmax=3.4e-3)
print('grid',r.nx,r.ny,round(time.time()-t0,1),flush=True)
one=lambda v:(lambda x:np.full(np.shape(x),v,float))
m=dict(speed=one(23.0),ax=one(0.5),ay=lambda x:3*np.sin(1.3*x),rain=one(0.55),spray=lambda x:0.55*np.exp(-((x-0.9)/0.10)**2)+0.35*np.exp(-((x-1.9)/0.1)**2))
for k in range(int(sys.argv[3])): r.frame((k-int(sys.argv[3]))/30,m,wipe=False)
print('pre',round(time.time()-t0,1),r.stats()[:3],flush=True)
H=[]
for k in range(N):
    r.frame(k/30,m,wipe=False); h,mm=r.maps(k/30); h=h[::-1].astype(np.float32)*1e-4  # mm of water
    gy,gx=np.gradient(gaussian_filter(h,1.0)); s=(slice(None,None,2),slice(None,None,2)); f=lambda a:np.clip(gaussian_filter(a,0.8)[s],-1,1)
    H.append(np.stack([np.int8(f(gx*3)*127),np.int8(f(gy*3)*127),np.int8(np.clip(gaussian_filter(h,0.8)[s]*1.0,0,1)*127)],-1))
    if k%10==0: print(k,round(time.time()-t0,1),h.max(),abs(gx).max(),flush=True)
np.savez_compressed(sys.argv[4],rain=np.stack(H)); print('done',os.path.getsize(sys.argv[4])/1e6,'MB',time.time()-t0)
