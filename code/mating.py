from sets import *
from scipy.optimize import least_squares
def tolock(m,h):
 R=local_pose(h);v=(m.vertices-R[:,3])@R[:,:3]
 sel=(np.max(np.abs(v),axis=1)<36)
 ix=sel[m.faces].all(1)
 f=m.faces[ix]
 return solid_local(v,f)
def solid_local(v,f):
 # Only for raster contact maps, not a closed body.
 from embreex import rtcore_scene,mesh_construction
 S=rtcore_scene.EmbreeScene()
 md=mesh_construction.TriangleMesh(S,v.astype('f'),np.asarray(f,'i'))
 return S,md
def depths(sc,uv):
 X=np.c_[uv,np.zeros(len(uv))].astype('f')
 vals=[]
 for sign in [-1,1]:
  ray=np.zeros_like(X);ray[:,2]=sign
  h=sc[0].run(X-ray*15,ray,output=1)
  z=sign*(h['tfar']-15);z[(h['primID']<0)|(abs(z)>12)]=np.nan
  vals.append(z)
 return vals
def inspect(m,h,where):
 R=local_pose(h);s=tolock(m,h)
 pitch={'A':20.14,'B':20.46}[h];x,y=np.meshgrid(np.arange(-14,14.04,.1),np.arange(-9,18.05,.1));P=np.c_[x.ravel(),y.ravel()]
 a,b=depths(s,P);aa=a.reshape(x.shape);bb=b.reshape(x.shape)
 ok=(abs(x)<12.95)&(y>-6.3)&(y<16.72)&np.isfinite(aa)
 ex=ok&~((abs(x)<5.3)&(y>4)&(y<12.6))&~((abs(x)<5.8)&(y<-4.9))&~((abs(x)>9.8)&(y>14.2))
 ex&=(aa-bb)>3.1
 ax=ex&(np.hypot(abs(x)-pitch/2,y)<2.4)
 stats=dict(plate_min_max_mm=[float(aa[ex].min()),float(aa[ex].max())],plate_p05_p50_p95_mm=np.quantile(aa[ex],[.05,.5,.95]).tolist(),head_min_max_mm=[float(bb[ax].min()),float(bb[ax].max())],support_mm=np.percentile((aa-bb)[ax],[5,50,95]).tolist())
 for sign in [-1,1]:
  # Incremental inspection on a transverse aperture line, not a gauge clearance claim
  uv=np.c_[np.full(501,sign*pitch/2),np.linspace(-5,5,501)]
  ave=depths(s,uv)[0];meas=uv[np.isnan(ave),1]
  stats['bore_width_'+str(sign)]=round(float(np.ptp(meas)+.02),4) if len(meas)>0 else 0
 value=np.clip(np.nan_to_num(aa)*180+128,0,255).astype(np.uint8)
 color=cv.applyColorMap(value,cv.COLORMAP_TURBO);color[~np.isfinite(aa)]=[32,29,24];color[~ex]=(color[~ex]*.5).astype('uint8')
 cv.imwrite(str(where/(h+'_seat.png')),color)
 return stats
def collisions(m,h,cover=.0,gap=.0,parts=None):
 # Direction of z mirrors between sides. Components are already in the original plate frame.
 R=local_pose(h);V=(m.vertices-R[:,3])@R[:,:3]
 blank=solid(m.vertices,m.faces)
 if parts is None:
  parts=hardware.build(pitch={'A':20.14,'B':20.46}[h],wall=3.5+gap+cover)
 vals={}
 for k,p in parts.items():
  if not (k.endswith('shaft') or k.endswith('inside_washer') or k.endswith('carrier') or k.endswith('inside_phillips')):continue
  L=np.eye(4);L[:3,:]=R;L[:3,3]+=R[:,2]*cover
  q=p.copy().apply_transform(L)
  box=solid(q.vertices,q.faces)
  A=(box^blank)
  assert str(A.status()).lower()=='no error'
  vals[k]=round(float(A.volume()),7)
 return vals
if __name__=='__main__':
 path=Path(sys.argv[1]);m=tm.load_mesh(path)
 data={}
 for h in 'AB':
  q=inspect(m,h,path.parent);q['as_observed']=collisions(m,h);print(h,q,flush=True);data[h]=q
 (path.parent/(path.stem+'_seats.json')).write_text(json.dumps(data,indent=2))

