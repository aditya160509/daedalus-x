# how the whole picture moves from frame to frame: shift in % of the width, zoom in %, and how rough that is
import sys,cv2,numpy as np
f,a,b=sys.argv[1],float(sys.argv[2]),float(sys.argv[3])
c=cv2.VideoCapture(f); fps=c.get(5); c.set(cv2.CAP_PROP_POS_MSEC,a*1000); last=None; R=[]
for i in range(int((b-a)*fps)):
    ok,g=c.read()
    if not ok: break
    h,w=g.shape[:2]; g=g[int(h*.16):int(h*.84)]; g=cv2.cvtColor(cv2.resize(g,(960,int(960*g.shape[0]/w))),6)
    if last is not None:
        p=cv2.goodFeaturesToTrack(last,500,.005,9)
        if p is None: R.append((np.nan,)*3); last=g; continue
        q,s,_=cv2.calcOpticalFlowPyrLK(last,g,p,None,winSize=(31,31),maxLevel=5); k=s[:,0]==1
        M,_=cv2.estimateAffinePartial2D(p[k],q[k],ransacReprojThreshold=1.5) if k.sum()>8 else (None,0)
        R.append((np.nan,)*3 if M is None else (*(M@np.array([480,g.shape[0]/2,1])-np.array([480,g.shape[0]/2])),(np.hypot(M[0,0],M[1,0])-1)*100))
    last=g
R=np.array(R); R[:,:2]/=9.6
step=int(fps/2)
for k in range(0,len(R)-step+1,step):
    r=R[k:k+step]; j=np.nanstd(np.diff(r,2,axis=0),axis=0) if len(r)>3 else 0
    print(f"{a+k/fps:6.1f}s x{np.nanmean(r[:,0]):6.2f} y{np.nanmean(r[:,1]):6.2f} zoom{np.nanmean(r[:,2]):6.2f} | rough x{j[0]:5.2f} y{j[1]:5.2f} z{j[2]:5.2f}")
