import sys,os,math
H=os.path.abspath('ref/rally/scene'); sys.path[:0]=[H,H+'/kit',os.path.dirname(H)+'/water']; os.environ['C2V_ASSETS_ALLOWED']='1'; sys.argv=['x']
import numpy as np
_cross=np.cross
def cross(a,b,*r,**k):
    a,b=np.asarray(a),np.asarray(b)
    if a.shape[-1]==2 and b.shape[-1]==2 and not r and not k: return a[...,0]*b[...,1]-a[...,1]*b[...,0]
    return _cross(a,b,*r,**k)
np.cross=cross   # numpy 2 no longer crosses flat vectors; NVIDIA's code was written for the older one
import bpy,build
import region_driver as rd
rd.GLOVE,rd.PALM,rd.THREAD=(.020,.020,.021),(.011,.011,.012),(.78,.42,.075)  # our gloves: black, sewn in gold
rd.SUIT,rd.SECOND=(.010,.010,.011),(.30,.17,.04)
from mathutils import Vector,Matrix
rep,base=build.build(dict(only={'WHEEL','DRIVER'},surface=False,motion=False,look=False,cams=False))
for p in rep['packages']:
    if p['status']!='skipped, stand-ins kept': print(p['id'],p['status'],p.get('objects'),p.get('polygons'),p.get('seconds'),str(p.get('error',''))[-900:])
for n in list(bpy.data.collections): 
    if n.name.startswith('PROXY'): build.drop_collection(n.name)
S=bpy.context.scene; S.frame_set(300); bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('out/driver.blend'),compress=True)
for c in bpy.data.collections: print(c.name,len(c.objects))
for o in bpy.data.objects:
    if o.name.startswith(('DRIVER','RIG','WHEEL_rim','GLOVE')) or 'glove' in o.name or 'helmet' in o.name: print(o.name,o.type,[round(v,3) for v in o.matrix_world.translation],[round(v,2) for v in o.dimensions],o.parent.name if o.parent else None)
