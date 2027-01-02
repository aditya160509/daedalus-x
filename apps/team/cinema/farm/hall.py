import sys,os,runpy,traceback
R=os.path.abspath('ref/nv-robot-badminton'); os.environ['FILM_ROOT']=R; out=os.path.abspath('out/hall.blend'); os.chdir(R)
import bpy; sys.path[:0]=[R+'/kit',R+'/scenes/common']
import samehash; samehash.start=lambda *a,**k:None
import numpy as np
import supplied; supplied.take=lambda package,use,fallback: fallback()  # the calculated stand-in, never the licensed library
_c=np.cross
def cross(a,b,*k,**q):
    a,b=np.asarray(a),np.asarray(b)
    return a[...,0]*b[...,1]-a[...,1]*b[...,0] if a.shape[-1]==2 and b.shape[-1]==2 else _c(a,b,*k,**q)
np.cross=cross
import types; cs=types.ModuleType('cuda_setup'); cs.__getattr__=lambda n:(lambda *a,**k:None); sys.modules['cuda_setup']=cs
sys.argv=['build.py','--','--only',os.environ.get('ONLY','HALL,ROOF'),'--no-look','--no-cams','--no-motion','--no-shot']
try: runpy.run_path('scenes/common/build.py',run_name='__main__')
except SystemExit as e: print('EXIT',e)
except Exception: traceback.print_exc()
for c in bpy.data.collections: print('COLL',c.name,len(c.all_objects),sum(len(o.data.polygons) for o in c.all_objects if o.type=='MESH'))
bpy.ops.wm.save_as_mainfile(filepath=out)
