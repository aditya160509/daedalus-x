# Flash test after WCAG 2.3.1: pairs of opposite changes of relative luminance >= 0.1 (darker one < 0.8) over 25 % of any 10 degree field, at most 3 in a second
import sys,glob,os,numpy as np
from PIL import Image
for d in sys.argv[1:]:
    fs=sorted(glob.glob(d+'/*.png')); n=[int(os.path.basename(f)[:-4]) for f in fs]
    L=[]
    for f in fs:
        a=np.asarray(Image.open(f).convert('RGB').resize((48,27),Image.BOX),float)/255
        a=np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4); L.append(a@(.2126,.7152,.0722))
    L=np.array(L); ev=[]
    ref=L[0].copy(); sign=np.zeros(ref.shape)
    for k in range(1,len(L)):
        up=(L[k]-ref>=.1)&(ref<.8); dn=(ref-L[k]>=.1)&(L[k]<.8)
        for m,s in((up,1),(dn,-1)):
            new=m&(sign!=s)
            # field of a third by a third of the picture
            best=max(new[y:y+9,x:x+16].mean() for y in range(0,19,3) for x in range(0,33,4))
            if best>=.25: ev.append((n[k],s,round(float(best),2)))
            sign[m]=s
        ref=np.where(up|dn,L[k],np.where(sign>0,np.maximum(ref,L[k]),np.where(sign<0,np.minimum(ref,L[k]),ref)))
    worst=max([sum(1 for e in ev if a<=e[0]<a+24) for a in n] or [0])
    print(d,'pictures',len(fs),'step',n[1]-n[0] if len(n)>1 else 0,'changes',ev,'| most opposite changes in one second',worst,'= flashes',worst/2,'(limit 3)')
