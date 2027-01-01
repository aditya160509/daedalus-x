"""More CC0 surfaces for the library: Poly Haven and ambientCG."""
import json,os,urllib.request,zipfile,io,sys
from PIL import Image
R='ref/rally/scene/assets'; I=json.load(open(R+'/index.json')); have={i['id'] for i in I['items']}
ex=[i for i in I['items'] if i['id']=='asphalt_01'][0]
if '-v' in sys.argv: print(json.dumps(ex,indent=1))
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'film-build/1.0'}),timeout=120).read()
def put(n,key,data):
    os.makedirs(f'{R}/pbr/{n}',exist_ok=True); im=Image.open(io.BytesIO(data)); im=im.convert('RGB') if key in('color','normal') else (im.point(lambda v:v/257).convert('L') if im.mode.startswith('I') else im.convert('L')); im.save(f'{R}/pbr/{n}/{key}.jpg',quality=94)
def add(n,size,keys,src):
    r=dict(ex); r.update(id=n,files={k:f'pbr/{n}/{k}.jpg' for k in keys},size_m=size,desc=n,source=src); I['items'].append(r); print(n,keys,flush=True)
for n in ['road_damaged','bitumen','brushed_concrete','concrete_floor_worn_001','dirty_concrete','aerial_asphalt_01','asphalt_02','asphalt_04','asphalt_track','corrugated_iron_02','painted_metal_shutter','leafy_grass','grass_path_2','concrete_wall_006','metal_grate_rusty']:
    if n in have: continue
    try: f=json.loads(get(f'https://api.polyhaven.com/files/{n}')); inf=json.loads(get(f'https://api.polyhaven.com/info/{n}'))
    except Exception as e: print(n,'not there',e); continue
    m={'color':'Diffuse','rough':'Rough','normal':'nor_gl','disp':'Displacement','ao':'AO'}; ks=[]
    for k,a in m.items():
        if a in f: put(n,k,get(f[a]['2k']['jpg']['url'])); ks.append(k)
    d=inf.get('dimensions') or [2000,2000]; add(n,[x/1000 for x in d[:2]] if isinstance(ex.get('size_m'),list) else d[0]/1000,ks,'Poly Haven CC0')
for n,f,s in [('acg_asphalt031','Asphalt031',1.5),('acg_asphalt026c','Asphalt026C',2.0),('acg_grass004','Grass004',1.6),('acg_rubber004','Rubber004',.3),('acg_corrugatedsteel005','CorrugatedSteel005',1.5),('acg_leather034c','Leather034C',.3),('acg_fabric030','Fabric030',.3),('acg_fingerprints009','Fingerprints009',.3)]:
    if n in have: continue
    try: z=zipfile.ZipFile(io.BytesIO(get(f'https://ambientcg.com/get?file={f}_2K-JPG.zip')))
    except Exception as e: print(n,'not there',e); continue
    ks=[]
    for k,a in {'color':'_Color.','rough':'_Roughness.','normal':'_NormalGL.','disp':'_Displacement.','ao':'_AmbientOcclusion.','metal':'_Metalness.'}.items():
        g=[x for x in z.namelist() if a in x]
        if g: put(n,k,z.read(g[0])); ks.append(k)
    add(n,[s,s] if isinstance(ex.get('size_m'),list) else s,ks,'ambientCG CC0')
json.dump(I,open(R+'/index.json','w'),indent=1)
