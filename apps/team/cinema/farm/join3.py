"""Newest picture of each shot -> f3/ in the order of cut.THIRD; melts gear into wheel, tears tunnel into race. join3.py folder,folder,..."""
import sys,os,glob,subprocess; sys.path.insert(0,'../apps/team/cinema'); import cut
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
D=sys.argv[1].split(','); OLD=('r2f','r2e','r2c','r2d','r2','r1')
WATCH={'feather','n_line','click','tick','heart','names','teeth','anchor','balance','train','flight'}
GOLD='--gold' in sys.argv  # the entrance in liquid gold in the place of the other
def find(s,k):
    if GOLD and s[:2]=='n_': s='m_'+s[2:]
    for d in (*D,*(OLD if s in WATCH or '--old' in sys.argv else ())):
        p=f'{d}/{s}/{k:04}.png'
        if os.path.exists(p): return os.path.abspath(p)
def link(a,b):
    os.makedirs(os.path.dirname(b),exist_ok=True)
    if os.path.lexists(b): os.remove(b)
    os.symlink(a,b)
os.makedirs('wv3/melt',exist_ok=True); light=lambda p:(np.asarray(Image.open(p).convert('RGB'),float)/255)**2.2
E=cut.V3['n_number'][1]-cut.FADE
for j in range(cut.FADE):  # the light of the number dies over the slits of the shutter
    a,b=find('n_number',E+j),find('n_door',j)
    if a and b:
        u=(j+1)/(cut.FADE+1); m=1-u*u*(3-2*u); Image.fromarray(np.uint8(np.clip(light(a)*m+light(b)*(1-m),0,1)**(1/2.2)*255+.5)).save(f'wv3/melt/n{j:04}.png')
import tear
for s in('tunnel','race_k'):
    for k in range(cut.V3[s][1]):
        p=find(s,k)
        if p: link(p,f'wv3/{s}/{k:04}.png')
subprocess.run(['blender/bin/python','../apps/team/cinema/tear.py','wv3','wv3/joined'],check=True)
# the gear of the watch is our wheel: rubber grows round it from outside to the axle
N=cut.V3['flight'][1]; rd=lambda p:(np.asarray(Image.open(p).convert('RGB'),float)/255)**2.2
os.makedirs('wv3/melt',exist_ok=True)
for j in range(cut.MELT):
    a,b=find('flight',N-cut.MELT+j),find('p_open',j)
    if not(a and b): continue
    a,b=rd(a),rd(b); h,w,_=a.shape; y,x=np.mgrid[0:h,0:w]; r=np.hypot(x-w/2,y-h/2)/(w*0.275); u=(j+1)/(cut.MELT+1)
    m=gaussian_filter(np.clip((r-(1.25-1.55*u))/0.5,0,1),w/300)[...,None]; m=m*m*(3-2*m)
    Image.fromarray(np.uint8(np.clip(a*(1-m)+b*m,0,1)**(1/2.2)*255+.5)).save(f'wv3/melt/{j:04}.png')
H=cut.V3['dive'][1]  # out of our hub grows the first wheel of the watch
for j in range(cut.HUB):
    a,b=find('dive',H-cut.HUB+j),find('click',j)
    if not(a and b): continue
    a,b=rd(a),rd(b); h,w,_=a.shape; y,x=np.mgrid[0:h,0:w]; r=np.hypot(x-w/2,y-h/2)/(w*0.58); u=(j+1)/(cut.HUB+1)
    m=gaussian_filter(np.clip((-0.3+1.7*u-r)/0.4,0,1),w/300)[...,None]; m=m*m*(3-2*m)
    Image.fromarray(np.uint8(np.clip(a*(1-m)+b*m,0,1)**(1/2.2)*255+.5)).save(f'wv3/melt/h{j:04}.png')
os.makedirs('f3',exist_ok=True); [os.remove(f) for f in glob.glob('f3/*')]
n=0; miss=[]; T=cut.V3['tunnel'][1]
for s,c in cut.THIRD:
    for k in range(c):
        p=find(s,k); q=None
        if s=='tunnel': q=f'wv3/joined/{k:04}.png'
        if s=='race_k': q=f'wv3/joined/{T-tear.LAP+k:04}.png'
        if s=='n_door' and k<cut.FADE: q=f'wv3/melt/n{k:04}.png'
        if s=='p_open' and k<cut.MELT: q=f'wv3/melt/{k:04}.png'
        if s=='click' and k<cut.HUB: q=f'wv3/melt/h{k:04}.png'
        if q and os.path.exists(q): p=os.path.abspath(q)
        if p: link(p,f'f3/{n:05}.png')
        else: miss.append((s,k))
        n+=1
from collections import Counter
print('pictures',n,'missing',len(miss),dict(Counter(s for s,_ in miss)),'seconds',n/24)
