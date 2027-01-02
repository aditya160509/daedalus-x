import glob,numpy as np,sys; sys.path.insert(0,'../apps/team/cinema'); import cut
from PIL import Image
from concurrent.futures import ThreadPoolExecutor as P
F=sorted(glob.glob('f3/*.png')); r=lambda f:np.asarray(Image.open(f).convert('L').resize((96,54)),float)/255
with P(4) as p: A=np.stack(list(p.map(r,F)))
n=[int(f[-9:-4]) for f in F]; d=np.abs(np.diff(A,axis=0)).mean((1,2)); m=A.mean((1,2))
S=[];
for s,c in cut.THIRD: S+=[(s,k) for k in range(c)]
cuts={i for i in range(1,len(S)) if S[i][0]!=S[i-1][0]}
print('pictures',len(F),'of',len(S))
for i in range(2,len(d)-2):
    loc=np.median(d[max(0,i-5):i+6]); 
    if i+1 not in cuts and d[i]>0.035 and d[i]>3.0*loc+0.01: print('jump',S[n[i+1]],round(n[i+1]/24,2),'s',round(d[i],3),'around',round(loc,3))
same=[S[n[i+1]] for i in range(len(d)) if d[i]<1e-5]; print('standing',len(same),same[:5]); dark=[S[n[i]] for i in range(len(m)) if m[i]<0.004]; print('black',len(dark),dark[:3],dark[-2:])
