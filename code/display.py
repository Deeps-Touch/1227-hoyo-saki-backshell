"""Interactive GLB representations in metres. Seams, normals, baked AO and loose hardware are display-only."""
from sets import *
sys.path.insert(0,str(Path('studio').resolve()))
import studio
def view_rotation():
 return np.diag([-1.,-1.,1.])
def orient(world=True,metres=True):
 H=np.eye(4);H[:3,:3]=view_rotation()@(M if world else np.eye(3))
 H[:3,3]=np.array([0,0,48.])-(H[:3,:3]@ctr if world else 0)
 if metres:H[:3]*=.001
 return H
def make_pads(stage):
 r=json.load(open('detail/local/interior.json'));r.update(json.load(open('detail/local/pad_low.json')))
 pads={}
 for k in ['pad_top','pad_sideA','pad_sideB','pad_mid','pad_low']:
  p=np.array(r[k]['corners_mm'])
  nx=39;ny=32 if k=='pad_top' else 19
  u,v=np.meshgrid(np.linspace(.025,.975,nx),np.linspace(.04,.96,ny))
  if k=='pad_top':
   v=v+(.12*(u-.5)**2-.028)*(1-v)
  u=u.ravel()[:,None];v=v.ravel()[:,None]
  Y=(1-v)*((1-u)*p[0]+u*p[1])+v*((1-u)*p[3]+u*p[2])
  direction=Y-O;l=np.linalg.norm(direction,axis=1);direction=direction/l[:,None]
  if k=='pad_top':
   D,ax,T=insert()
   loc=(Y-T)@ax
   ux=np.clip(loc[:,0]/24.05,-1,1)
   a,b,c,d=D['parametric']['abcd']
   loc[:,1]+=(1-ux*ux)*(a+b*ux+c*ux*ux)*(1-v.ravel())**6
   loc[:,1]=np.minimum(loc[:,1],8.83+(1-ux*ux)*(a+b*ux+c*ux*ux)-1.25)
   Y=loc@ax.T+T
   direction=Y-O;l=np.linalg.norm(direction,axis=1);direction=direction/l[:,None]
  h=stage.scene.run(np.broadcast_to(O,direction.shape).astype('f'),direction.astype('f'),output=True)
  L=h['tfar'].copy()
  valid=(h['primID']>=0)&(abs(L-l)<13)
  if not np.all(valid):
   from scipy.interpolate import griddata
   uv=np.c_[u,v]; L[~valid]=griddata(uv[valid],L[valid],uv[~valid],method='nearest')
  print(k,int(valid.sum()),'/',len(valid))
  L=gaussian_filter(L.reshape(ny,nx),.76).ravel()
  front=O+direction*(L-1.12)[:,None]
  back=O+direction*(L-.04)[:,None]
  j=np.arange(nx*ny).reshape(ny,nx);a=j[:-1,:-1].ravel()
  F=np.vstack([np.c_[a,a+1,a+nx+1],np.c_[a,a+nx+1,a+nx]])
  b=np.r_[j[0,:-1],j[:-1,-1],j[-1,:0:-1],j[:0:-1,0]];c=np.roll(b,-1);n=nx*ny
  f=np.vstack([F,F[:,::-1]+n,np.c_[b,b+n,c+n],np.c_[b,c+n,c]])
  m=tm.Trimesh(vertices=np.vstack([front,back]),faces=f,process=False)
  if m.volume<0:m.invert()
  assert m.is_volume
  m.visual=tm.visual.TextureVisuals(material=tm.visual.material.PBRMaterial(baseColorFactor=[30,27,29,255],metallicFactor=.01,roughnessFactor=.96))
  pads[k]=m
 return pads
def display(src,out,assembly=False,shade=(218.,138.,110.),add_pad=True):
 stage=studio.Studio(src,assembly=False,samples=64,cache=Path(src).parents[1]/'aocache')
 face=stage.faceid
 q=np.empty(len(stage.n),dtype=np.int32);q[face.ravel()]=stage.f.ravel()
 V=stage.v[q];N=stage.n
 colors=np.clip(np.array(shade)[None,:]*np.maximum(stage.ambient[:,None],.1)**1.14,0,255)
 colors=np.c_[colors,np.full(len(V),255)].astype('uint8')
 body=tm.Trimesh(vertices=V,faces=face,vertex_normals=N,vertex_colors=colors,process=False)
 H=orient();out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
 scene=tm.Scene()
 scene.add_geometry(body.apply_transform(H),geom_name='Resin',node_name='Shell')
 if assembly:
  parts={**hardware.located('A'),**hardware.located('B')}
  if add_pad:parts.update(make_pads(stage))
  for name,b in parts.items():
   b.apply_transform(H)
   scene.add_geometry(b,geom_name=name,node_name=name)
 def set_plastic(tree):
  mats=tree.setdefault('materials',[])
  idx=len(mats)
  mats.append({'name':'Satin resin','pbrMetallicRoughness':{'baseColorFactor':[1.,1.,1.,1.],'metallicFactor':0.0,'roughnessFactor':0.72}})
  for item in tree['meshes']:
   if item.get('name')=='Resin':item['primitives'][0]['material']=idx
 out.write_bytes(tm.exchange.gltf.export_glb(scene,include_normals=True,tree_postprocessor=set_plastic))
 z=tm.load_scene(out);assert len(z.geometry)==len(scene.geometry)
 print('GLB',out.name,'bytes',out.stat().st_size,'parts',len(z.geometry),'bounds',np.round(z.bounds*1000,1))
if __name__=='__main__':
 where=Path(sys.argv[1]);out=where/'views'
 for k in sys.argv[2:]:
  source=where/'photo_frame'/(('back' if k=='assembly' else 'strip' if k=='test' else k)+'.stl')
  display(source,out/(k+'.glb'),k in ['assembly','test'],(160.,195.,202.) if k=='light' else (222.,141.,113.),k!='test')

