"""Order tracking of the recording: turns of the crank in each moment, how strong each half order is at each speed, and the hiss."""
import numpy as np
from scipy.io import wavfile
from scipy.signal import stft,butter,sosfiltfilt
from scipy.ndimage import median_filter,gaussian_filter1d
r,x=wavfile.read('v10/ref.wav'); x=x.astype(float)/32768; m=x.mean(1)
hop=600; N=4096; f,t,Z=stft(m,r,nperseg=N,noverlap=N-hop,padded=False,boundary=None); S=20*np.log10(np.abs(Z)+1e-7)
S=S-np.stack([gaussian_filter1d(s,18) for s in S.T],1)   # only what sticks out
C=np.arange(120,345,0.75); O=np.array((2.5,5,7.5,10,12.5,15)); W=np.array((1,1,1,.9,.7,.5))
pen=np.array((1.25,3.75,6.25,8.75)) 
E=np.zeros((len(C),len(t)))
idx=lambda q:np.clip(q/(r/N),0,len(f)-2)
def at(q):
    i=idx(q); a=i.astype(int); w=(i-a)[:,None]; return S[a]*(1-w)+S[a+1]*w
for o,w in zip(O,W): E+=w*np.clip(at(C*o),-6,18)
for o in pen: E-=.35*np.clip(at(C*o),-6,18)
# best way through: 3 Hz a step at most
B=E[:,0].copy(); P=np.zeros(E.shape,int); R=7
for j in range(1,len(t)):
    c=np.full((2*R+1,len(C)),-1e9)
    for d in range(-R,R+1):
        a=np.roll(B,d); 
        if d>0:a[:d]=-1e9
        if d<0:a[d:]=-1e9
        c[d+R]=a-.25*abs(d)
    k=c.argmax(0); P[:,j]=np.arange(len(C))-(k-R); B=c[k,np.arange(len(C))]+E[:,j]
p=np.zeros(len(t),int); p[-1]=B.argmax()
for j in range(len(t)-1,0,-1): p[j-1]=P[p[j],j]
c=gaussian_filter1d(C[p].astype(float),3); conf=median_filter(E[p,np.arange(len(t))],31)
print('rpm each 2 s',' '.join(f'{v*60/1000:.1f}{"" if q>14 else "?"}' for v,q in zip(c[::160],conf[::160])))
# warp to constant turns, spectrum per half order
T=np.arange(len(m))/r; cc=np.interp(T,t,c); ph=np.cumsum(cc)/r; K=128 # samples a turn
lev=np.sqrt(gaussian_filter1d(m**2,2400))
H=90; rows=[]; turns=32
for a in range(0,int(ph[-1])-turns,8):
    g=a+np.arange(turns*K)/K; tt=np.interp(g,ph,T); mid=tt[len(tt)//2]; q=np.interp(mid,t,conf)
    if q<15: continue
    y=np.interp(tt,T,m)*np.hanning(len(g)); F=np.abs(np.fft.rfft(y))/len(g)*4
    k=np.arange(1,H+1)*turns//2; pk=np.maximum.reduce([F[k-1],F[k],F[k+1]]); bg=np.array([np.median(F[max(1,i-7):i+8]) for i in k])
    l=np.interp(mid,T,lev); rows.append(np.r_[np.interp(mid,t,c),l,pk/l,bg/l])
A=np.array(rows); print('pieces',len(A))
bins=np.arange(130,331,20); tab=[];ns=[]
for b in bins:
    s=A[np.abs(A[:,0]-b)<14]
    if len(s)<6: tab.append(None);ns.append(None);continue
    w=s[s[:,1]>np.percentile(s[:,1],40)]; tab.append(np.median(w[:,2:2+H],0)); ns.append(np.median(w[:,2+H:],0))
ok=[i for i,v in enumerate(tab) if v is not None]; print('speeds',[int(bins[i]*60) for i in ok])
tab=np.array([tab[i] for i in ok]); ns=np.array([ns[i] for i in ok]); tone=np.sqrt(np.maximum(tab**2-(1.6*ns)**2,0))
for i,b in zip(range(len(ok)),[bins[i] for i in ok]):
    o=np.argsort(-tone[i])[:9]; print(int(b*60),' '.join(f'{(j+1)/2:g}:{20*np.log10(tone[i][j]+1e-5):.0f}' for j in sorted(o)))
np.savez('v10/fit.npz',turns=bins[ok].astype(float),tone=tone.astype(np.float32),hiss=ns.astype(np.float32)); np.savez('v10/track.npz',t=t,c=c,conf=conf)
