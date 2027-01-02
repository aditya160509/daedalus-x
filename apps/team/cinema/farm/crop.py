import sys,numpy as np; sys.path.insert(0,'../apps/team/cinema'); import air3
from PIL import Image
from pathlib import Path
for f in sys.argv[1:]:
    r=air3.read(Path(f)); a=air3.look(r['light']); d=np.clip(np.log(np.maximum(r['deep'],.1))/5,0,1)[...,None].repeat(3,-1)
    n=Path(f).stem; b=np.asarray(Image.open(f'out/look/{n}.png'),float)/255 if Path(f'out/look/{n}.png').exists() else a
    Image.fromarray(np.uint8(np.hstack([a,d,b])*255)).save(f'out/crop-{n}.png')
