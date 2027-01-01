"""Grows ten oaks with `tree_oak.py` of f1-round2 (GPL 3, see licenses/) and keeps their shapes: `oaks.npz`.

Run once, from film-work/ (see setup.sh):    blender/bin/python ../apps/team/cinema/oaks.py
"""

import sys
import time

sys.path[:0] = ["ref/f1round2/world/items", "ref/f1round2/world"]
sys.argv = ["x"]
import bpy  # noqa: E402
import numpy as np  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
import tree_oak as T
out={}
for n,s in enumerate(T._source_specs(0,2,8)):
    t=time.time(); tr=T.Tree(s["seed"],s["form"],s["lod"],age=s["age"],lean_deg=s["lean_deg"],lean_az=s["lean_az"],n_dead=s["n_dead"],ivy=False).grow()
    V,Q,Tt,PM,att=tr.mesh(); V=np.asarray(V,np.float32); Q=np.asarray(Q,np.int32).reshape(-1,4); Tt=np.asarray(Tt,np.int32).reshape(-1,3); PM=np.asarray(PM)
    V=V-[V[:,0].mean(),V[:,1].mean(),V[:,2].min()]; h=V[:,2].max(); w=np.ptp(V[:,:2],axis=0).max()
    print(n,s['lod'],s['form'],'h',round(float(h),1),'w',round(float(w),1),'quads',len(Q),'tris',len(Tt),'mats',np.bincount(PM.astype(int)),round(time.time()-t,1),'s',flush=True)
    out[f'{n}/v']=(V/[w,w,h]).astype(np.float32); out[f'{n}/q']=Q; out[f'{n}/t']=Tt; out[f'{n}/m']=PM.astype(np.int8)
np.savez_compressed('data/oaks.npz',**out)
