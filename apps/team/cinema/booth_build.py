import sys,os
R=os.path.abspath('ref/nv-projection-booth'); H=R+'/scenes/booth'; sys.path[:0]=[H,R+'/kit',R+'/tools']
import numpy as np
_c=np.cross
def cross(a,b,*r,**k):
    a,b=np.asarray(a),np.asarray(b)
    return a[...,0]*b[...,1]-a[...,1]*b[...,0] if a.shape[-1]==2 and b.shape[-1]==2 else _c(a,b,*r,**k)
np.cross=cross
import bpy,importlib,traceback,time
bpy.ops.wm.read_factory_settings(use_empty=True)
import cuda_setup; cuda_setup.enable_cuda=lambda *a,**k: None
import base; base.build_base()
blank=set(o.name for o in bpy.data.objects)
for n in ('room','power','bench','break'):
    t=time.time()
    try:
        importlib.import_module('region_'+n).build(); c=bpy.data.collections.get(n.upper()); print('REGION',n,'ok',round(time.time()-t,1),len(c.all_objects) if c else None,flush=True)
    except Exception: print('REGION',n,'ERR',traceback.format_exc()[-700:],flush=True)
print([ (c.name,len(c.all_objects)) for c in bpy.data.collections])
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('out/booth.blend'),compress=True)
