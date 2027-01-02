"""What is rendered already and has not changed since: links in ready/, so that order.py asks only for the rest. Look at it again after every change of code."""
import os,shutil
ALL=range(999)
KEEP=[('r5',{'feather':ALL,'n_line':ALL,'wings':ALL}),
 ('r1',dict.fromkeys(('click','tick','heart','names','teeth','anchor','balance','train','flight'),ALL)),
 ('r1a',dict.fromkeys(('click','tick','heart','names','teeth','anchor','balance','train','flight'),ALL)),
 ('t3',{'race_r':ALL,'race_g':ALL,'race_f':ALL,'race_e':ALL,'race_k':ALL,'race_j':ALL,'dive':[*range(50),*range(72,400)],'tunnel':ALL,'n_name':ALL,'n_wheel':ALL,'n_number':ALL,'n_crest':ALL,'p_lock':ALL,'reach':range(30)}),
 ('t5',{'race_m':range(41),'reach':[*range(30),*range(88,110)]})]
shutil.rmtree('ready',ignore_errors=True); n={}
for d,w in KEEP:
    for s,ks in w.items():
        for k in ks:
            p=f'{d}/{s}/{k:04}.png'
            if os.path.exists(p):
                os.makedirs(f'ready/{s}',exist_ok=True); q=f'ready/{s}/{k:04}.png'
                if os.path.lexists(q): os.remove(q)
                os.symlink(os.path.abspath(p),q); n[s]=n.get(s,0)+1
print(sum(n.values()),n)
