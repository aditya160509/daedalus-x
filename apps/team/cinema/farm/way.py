import sys,os; sys.path.insert(0,'../apps/team/cinema'); os.environ['FILM']='v3'
from pathlib import Path
import numpy as np, land
land.FOLDER[0]=Path('data')
import dive
F=np.arange(0,350,0.5)
E=[dive.eye(float(f)) for f in F]
P=np.array([np.array(e[0])*.025 for e in E]); A=np.array([np.array(e[1])*.025 for e in E]); t=F/24
d=A-P; yaw=np.unwrap(np.arctan2(d[:,1],d[:,0])); pit=np.arctan2(d[:,2],np.hypot(d[:,0],d[:,1]))
v=np.gradient(P,t,axis=0); sp=np.linalg.norm(v,axis=1); ac=np.linalg.norm(np.gradient(v,t,axis=0),axis=1)
wy=np.degrees(np.gradient(yaw,t)); wp=np.degrees(np.gradient(pit,t)); ta=np.hypot(np.gradient(wy,t),np.gradient(wp,t))
for a in range(0,700,14): s=slice(a,a+14); print(f"{23.46+F[a]/24:6.2f}s h{P[a,2]:6.1f} v{sp[s].mean():6.1f} g{ac[s].max()/9.81:6.1f} yaw{wy[s].mean():7.1f} pitch{wp[s].mean():6.1f} turnacc{ta[s].max():7.0f}")
