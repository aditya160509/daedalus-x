import sys,os,json; sys.path.insert(0,'../apps/team/cinema'); import cut
from PIL import Image
have=sys.argv[1].split(','); new=set(x for x in sys.argv[2].split(',') if x) ; L=[]
def ok(s,k):
    for d in have:
        p=f'{d}/{s}/{k:04}.png'
        if os.path.exists(p):
            try: Image.open(p).verify(); return True
            except Exception: os.remove(p)
S=sys.argv[3].split(",") if len(sys.argv)>3 else ["n_name","n_wheel","n_number","n_door","n_crest","dive","p_open","p_close","p_lock","tunnel","race_k","race_m","race_n","race_c","race_e","race_f","race_g","race_h","race_j","wings","crest","paper","hand","alone","click_off"]
from collections import Counter
for s in S:
    for k in range(cut.V3[s][1]):
        if s in new and not(s=='dive' and k<88) or not ok(s,k): L.append([s,k+1])
print(len(L),dict(Counter(a for a,_ in L)),file=sys.stderr)
print(json.dumps({"film":"v3","wide":960,"samples":12,"every":1,"stills":L}))
