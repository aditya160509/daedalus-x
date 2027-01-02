import sys,os; sys.path.insert(0,'../apps/team/cinema'); os.environ['FILM']='v3'
from pathlib import Path
import numpy as np, land
land.FOLDER[0]=Path('data').resolve()
import dive,lap
from mathutils import Vector
step=6
F=np.arange(0,300,1.0); E=[dive.eye(float(f)) for f in F]
P=np.array([np.array(e[0])*.025 for e in E]); A=np.array([np.array(e[1])*.025 for e in E]); t=F/24
D=A-P; D/=np.linalg.norm(D,axis=1)[:,None]; yaw=np.unwrap(np.arctan2(D[:,1],D[:,0]))
v=np.gradient(P,t,axis=0); sp=np.linalg.norm(v,axis=1); g=np.linalg.norm(np.gradient(v,t,axis=0),axis=1)/9.81
here=lap.spot('dive')
# growth of the picture: how ground points in the middle of it run apart from picture to picture
def grow(k):
    R=np.cross(D[k],(0,0,1)); R/=np.linalg.norm(R); U=np.cross(R,D[k]); pts=[]
    for a in np.linspace(-.35,.35,6):
        for b in np.linspace(-.18,.12,5):
            d=D[k]+R*a+U*b
            if d[2]<-.01: pts.append(P[k]+d*min((P[k][2]-0.3)/-d[2],3000))
    if len(pts)<4: return np.nan
    pts=np.array(pts)
    def pr(q):
        R=np.cross(D[q],(0,0,1)); R/=np.linalg.norm(R); U=np.cross(R,D[q]); w=pts-P[q]; z=w@D[q]; return np.c_[w@R/z,w@U/z],z
    (x,_),(y,z)=pr(k),pr(k+1); ok=z>1; x,y=x[ok],y[ok]
    if ok.sum()<4: return np.nan
    x=x-x.mean(0); y=y-y.mean(0); return (np.sqrt((y**2).sum()/(x**2).sum())-1)*100
for k in range(0,292,step):
    c=np.array(lap.stand('dive',0,F[k],leaning=False)@Vector((1.3,0,.4)))-P[k]
    R=np.cross(D[k],(0,0,1)); R/=np.linalg.norm(R); U=np.cross(R,D[k]); z=c@D[k]
    print(f"{int(F[k]):4d} h{P[k][2]:6.1f} v{sp[k]:6.1f} g{g[k]:5.1f} yaw/s{np.degrees(np.gradient(yaw,t))[k]:6.1f} grow{grow(k):6.2f} | car {np.linalg.norm(c):6.1f} m u{.5+c@R/z*35/36:5.2f} v{.5-c@U/z*35/20.25:5.2f}")
