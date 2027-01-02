"""Photographed evening skies (Poly Haven, CC0) made small: clamped sun, half floats, DWAA. Writes data/skies.json with where the sun is and what the horizon looks like."""
import OpenEXR,numpy as np,json,glob,os
out={}
import sys
old=json.load(open('data/skies/skies.json')); out.update(old)
for f in [f'data/skies/{k}_puresky.exr' for k in sys.argv[1:]]:
    k=os.path.basename(f)[:-12]
    with OpenEXR.File(f,separate_channels=True) as x:
        c=x.channels(); a=np.stack([c[n].pixels for n in ('R','G','B')],-1).astype(np.float32)
    H,W=a.shape[:2]; L=a@[.2126,.7152,.0722]
    up=L[:H//2]; lim=np.percentile(up,99.97); r,q=np.nonzero(up>=lim); w=up[r,q]
    ang=(q+.5)/W*2*np.pi; u=(np.angle((w*np.exp(1j*ang)).sum())/(2*np.pi))%1; el=90-180*((r*w).sum()/w.sum()+.5)/H
    v=np.linspace(90,-90,H); mean=float((np.minimum(up,lim)*np.cos(np.radians(v[:H//2]))[:,None]).sum()/(np.cos(np.radians(v[:H//2])).sum()*W))
    g=.20/mean; a*=g; M=40.; l=a.max(-1,keepdims=True); a=np.where(l>M,a*M/np.maximum(l,1e-6),a)
    a=np.roll(a,int(round((.5-u)*W)),1)   # the sun to the middle of the picture
    band=a[int(H*(90-3)/180):int(H*.5)-2].mean(0); d=np.abs((np.arange(W)+.5)/W-.5)*360
    near=np.median(a[int(H*(90-3)/180):int(H*.5)-2][:,d<25].reshape(-1,3),0); far=band[d>70].mean(0)
    OpenEXR.File({'type':OpenEXR.scanlineimage,'compression':OpenEXR.DWAA_COMPRESSION},{'RGB':a.astype(np.float16)}).write(f'data/skies/{k}.exr')
    out[k]=dict(up=round(float(el),2),near=[round(float(t),3) for t in near],far=[round(float(t),3) for t in far]); print(k,out[k],'u',round(u,3),'top',round(float(l.max()),0),os.path.getsize(f'data/skies/{k}.exr')//1000,'KB')
json.dump(out,open('data/skies/skies.json','w'),indent=1)
