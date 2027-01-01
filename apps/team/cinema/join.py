"""Newest picture of each shot -> one folder in film order; the wave in between. Then ffmpeg."""
import sys,os,glob,subprocess; sys.path.insert(0,'../apps/team/cinema'); import cut
out='f2'; os.makedirs(out,exist_ok=True)
for f in glob.glob(out+'/*'): os.remove(f)
def find(s,k):
    for d in ('r2f','r2e','r2c','r2d','r2','r1'):
        p=f'{d}/{s}/{k:04}.png'
        if os.path.exists(p): return p
os.makedirs('wv/rage',exist_ok=True); os.makedirs('wv/race_0',exist_ok=True)
miss=[]; n=0
for s in ('rage','race_0'):
    for k in range(cut.V3[s][1]):
        p=find(s,k)
        if p:
            t=f'wv/{s}/{k:04}.png'
            if os.path.lexists(t): os.remove(t)
            os.symlink(os.path.abspath(p),t)
if '--wave' in sys.argv: subprocess.run(['blender/bin/python','../apps/team/cinema/wave.py','wv','wv/joined'],check=True)
for s,c in cut.SECOND:
    for k in range(c):
        p=f'wv/joined/{k+(40 if s=="race_0" else 0):04}.png' if s in('rage','race_0') else find(s,k)
        if not p or not os.path.exists(p): miss.append((s,k)); p=None
        if p: os.symlink(os.path.abspath(p),f'{out}/{n:05}.png')
        n+=1
print('pictures',n,'missing',len(miss),miss[:6], 'seconds',n/24)
