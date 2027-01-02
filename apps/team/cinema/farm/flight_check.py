import sys; sys.path.insert(0,'../apps/team/cinema'); from pathlib import Path; import numpy as np, land; land.FOLDER[0]=Path('data').resolve()
import dive,lap; from mathutils import Vector
here=lap.spot('dive'); mid,out,roof=dive.seat(); S=.025; side=np.array((out[1],-out[0])); last=None
E=np.array(here.place((*(mid+out*17.3+side*20),roof-2.4)))
for f in [*range(126,190,2)]:
    e,a,*_=dive.eye(f); e=np.array(e)*S; a=np.array(a)*S; d=(a-e)/np.linalg.norm(a-e); r=np.cross(d,(0,0,1)); r/=np.linalg.norm(r); u=np.cross(r,d)
    q=E-e; y=.5-(q@u)/(q@d)*35/20.25 if q@d>.5 else 9
    c=np.array(lap.stand('dive',0,f,leaning=False)@Vector((52*S,0,15*S)))-e
    print(f,'s%.2f'%dive.second(f),'edge y %.2f'%y,'car u %.2f v %.2f dist %.0f'%(.5+c@r/(c@d)*35/36,.5-c@u/(c@d)*35/20.25,np.linalg.norm(c)),'step %.2f turn %.2f'%((0,0) if last is None else (np.linalg.norm(e-last[0])/2,np.degrees(np.arccos(np.clip(d@last[1],-1,1)))/2))); last=(e,d)
