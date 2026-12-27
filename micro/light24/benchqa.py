from build24 import *
import re,html,zipfile
from embreex import rtcore_scene,mesh_construction
qa=D/'qa'
s=62/59
q={}
B=np.dtype([('normal','<f4',3),('v','<f4',(3,3)),('attr','<u2')])
def raw(path):
 return np.memmap(path,dtype=B,mode='r',offset=84)['v']
def mf(file):
 with zipfile.ZipFile(file) as a:
  xml=a.read('3D/3dmodel.model')
 assert b'unit="millimeter"' in xml[:100]
 info=json.loads(html.unescape(re.search(b'<metadata name="atlas:Settings">(.*?)</metadata>',xml).group(1).decode()))
 def parse(kind,start,parts,dtype):
  elem=xml.split(b'<'+kind+b'>',1)[1].split(b'</'+kind+b'>',1)[0].replace(start,b' ').replace(b'"/>',b' ')
  for term in parts:elem=elem.replace(term,b' ')
  return np.fromstring(elem,dtype=dtype,sep=' ').reshape(-1,3)
 x=parse(b'vertices',b'<vertex x="',[b'" y="',b'" z="'],'d')
 f=parse(b'triangles',b'<triangle v1="',[b'" v2="',b'" v3="'],'i')
 return x,f,info
def sample(x,f,side,shape,meta):
 R,T=meta[:,:3],meta[:,3];raw=(x-T*s)@R
 mask=np.max(abs(raw),axis=1)<36
 cloud=rtcore_scene.EmbreeScene();mesh=mesh_construction.TriangleMesh(cloud,raw.astype('f'),np.asarray(f[mask[f].all(1)],'i'))
 pitch=20.14 if side=='A' else 20.46
 edge=8.422307 if side=='A' else 8.517863
 mult=s if shape=='scale' else 1.
 y=edge*(mult-s)
 L=3.2 if shape=='circle' else 5.4*mult
 W=3.2 if shape=='circle' else 2.6*mult
 boxes=[]
 for sign in (-1,1):
  C=sign*pitch*.5*mult
  a=np.linspace(-4,4,8001)
  uv=np.vstack([np.c_[C+a,np.full_like(a,y)],np.c_[np.full_like(a,C),y+a]])
  O=np.c_[uv,np.full(len(uv),-8.)].astype('f');N=np.zeros_like(O);N[:,2]=1
  h=cloud.run(O,N,output=True);open_=(h['primID']<0)|(h['tfar']>16)
  if shape=='blank':
   assert not open_.any()
   continue
  dims=[]
  for z,nom in zip(np.split(open_,2),[L,W]):
   ext=np.ptp(a[z])+.001
   assert abs(ext-nom)<.02,(side,shape,ext,nom)
   assert abs(a[z].max()+a[z].min())<.005
   dims.append(round(float(ext),4))
  boxes.append(dims)
 return boxes
for k in ('24','25'):
 base=Path('v'+k);n=69 if k=='24' else 44
 datum=read(base/'datum.json')
 label='v2.'+k[1]
 for mode in ('scale','blank','circle','fixed'):
  key='web'+k+'-'+mode;data={'version':label,'mode':mode};p=qa/key
  src=base/('back.stl' if mode=='scale' else 'solid/solid.stl')
  original=tm.load_mesh(src)
  dx=original.bounds.mean(0);dx[2]=original.bounds[0,2]
  a=raw(p.with_suffix('.stl'))
  assert checksum(p.with_suffix('.stl'))==checksum(qa/(key.replace('web','local')+'.stl'))
  tri=np.asarray(a)
  if mode!='fixed':
   b=p.with_suffix('.3mf')
   assert checksum(b)==checksum(qa/(key.replace('web','local')+'.3mf'))
   X,F,info=mf(b)
   assert np.array_equal(tri,X[F].astype('f'))
   assert info['sourceSTL_SHA256']==checksum(src) and info['version']==label and info['targetCm']==62 and info['rotate']==[0,0,0]
   data.update(title=info['title'],partName=info['partName'],mf_matches=True)
  else:
   z=tm.load_mesh(p.with_suffix('.stl'));X=z.vertices;F=z.faces
  model=tm.Trimesh(X,F,process=False)
  assert model.is_volume and model.euler_number==2-2*(n+(0 if mode=='blank' else 4))
  x=X+dx*s
  d=cKDTree(x).query(original.vertices*s)[0]
  far=np.minimum.reduce([np.linalg.norm(original.vertices-np.array(datum[h])[:,3],axis=1) for h in 'AB'])>19
  dd=d[far] if mode in ('fixed','circle') else d
  data.update(geometric_reference_max_mm=float(dd.max()),triangles=len(F),volume_cm3=model.volume/1000,genus=int((2-model.euler_number)//2))
  assert dd.max()<.0001
  data['slots']={side:sample(x,F,side,mode,np.array(datum[side])) for side in 'AB'}
  print(key,data,flush=True)
  q[key]=data
write(qa/'geometry.json',q)
