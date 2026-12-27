"""Back shell surface loft, aperture booleans and trim studies. Right-handed, mm."""
from ribs import *
import trimesh as tm,manifold3d as md
from scipy.ndimage import gaussian_filter1d
import time
from shapely.geometry import Point,LineString
sys.path.append('detail')
import hardware,badge
Man=md.Manifold
def solid(V,F):
 return Man(md.Mesh64(vert_properties=np.ascontiguousarray(V,'d'),tri_verts=np.ascontiguousarray(F,'uint64')))
def mesh(m):
 q=m.to_mesh64();return tm.Trimesh(q.vert_properties[:,:3],q.tri_verts,process=False)
def stats(m,name):
 print(name,m.status(),m.num_tri(),'faces',m.genus(),'handles',round(m.volume()*.001,3),'cm3',np.array(m.bounding_box()).round(2),flush=True)
def ringface(i,j,ri,rj):
 if ri==1:
  b=np.arange(rj);return np.column_stack((np.full(rj,i),j+(b+1)%rj,j+b))
 h=np.arange(ri);a=i+h;b=i+(h+1)%ri
 if rj==ri:
  c=j+h;d=j+(h+1)%ri
  return np.vstack([np.c_[a,b,d],np.c_[a,d,c]])
 assert rj==2*ri
 c=j+2*h;d=c+1;e=j+(2*h+2)%rj
 return np.vstack([np.c_[a,b,d],np.c_[b,e,d],np.c_[a,d,c]])
def loft(g,th,count=768,step=1.12):
 assert count%64==0 and count>=128
 # Colatitude starts at the closed back and ends at the profiled lip.
 tang=[];azi=[];faces=[];old=1;index=0;size=1
 levels=int(round(241/step))
 s=np.linspace(.0,1,levels+1)[1:]
 tang.append(np.array([0.]));azi.append(np.array([0.]))
 for f in s:
  n=count
  while n>count//64 and n/2>=np.sin(f*1.7)*count*1.1:n//=2
  if f==s[0]:n=count//64
  if old>1:n=min(n,2*old)
  a=np.arange(n)*(360/n)
  end=g.rim(a)
  t=99*f+f**2.5*(end-99)
  tang.append(t);azi.append(a)
  faces.append(ringface(index,size,old,n))
  old=n;index=size;size+=n
 T=np.concatenate(tang);A=np.concatenate(azi)
 X=g.point(T,A);norm=g.normal(T,A)
 w=th(X)
 I=X-w[:,None]*norm
 # Bounded construction at the occluded mounting pads. Maintain the surveyed curvature beyond the screw seats.
 if os.environ.get('PAD','1')=='1':
  for key in 'AB':
   H=hardware.pose(key)
   for surface,z0 in [(X,0.),(I,-3.498)]:
    x,y,z=((surface-H[:3,3])@H[:3,:3]).T
    weight=ramp((17.4-abs(x))/3.1)*ramp((11.8-y)/4.6)*ramp((y+13)/4)*ramp((3.25-abs(z-z0))/1.5)
    surface+=((z0-z)*weight)[:,None]*H[None,:3,2]
 # Rounded corners along the lip, with separate rails so all vertices remain paired.
 L=np.arange(size-count,size)
 # Follow the actual adjusted endpoints, including the flattened screw lands.
 u=X[L];inner=I[L];tie=u-inner
 n=tie/np.linalg.norm(tie,axis=1)[:,None]
 e=np.roll(u,-1,axis=0)-np.roll(u,1,axis=0)
 v=np.cross(n,e)
 v/=np.linalg.norm(v,axis=1)[:,None]
 ref=g.point(T[L],A[L])-g.point(T[L]-.08,A[L])
 v*=np.sign(np.sum(ref*v,axis=1))[:,None]
 r=.30
 offset=[(r-r*np.cos(j),r-r*np.sin(j)) for j in [np.pi/3,np.pi/6,0.]]
 Z=[]
 X[L]-=v*r;I[L]-=v*r
 for dt,dn in offset:
  Z.append(u-v*dt-n*dn)
 for dt,dn in reversed(offset):
  Z.append(inner-v*dt+n*dn)
 # Remove duplicate rails if the step is unusually small.
 V=np.vstack([X,I]+Z)
 F=np.vstack(faces);side=[]
 ids=[size-count]+[2*size+i*count for i in range(len(Z))]+[2*size-count]
 for i,j in zip(ids,ids[1:]):side.append(ringface(i,j,count,count))
 tri=np.vstack([F,F[:,::-1]+size]+side)
 m=solid(V,tri)
 return m,(V,tri,T,A,w)
def vents(path,scale=1.):
 rows=json.load(open(path));p=np.array([v['profile_mm'] for v in rows])*scale
 u=np.array([v['u'] for v in rows]);v=np.array([v['v'] for v in rows]);n=np.array([v['n'] for v in rows])
 c=np.array([v['center'] for v in rows])
 X=c[:,None]+p@np.stack([u,v],axis=1)
 N,J=p.shape[:2]
 # closed extrusions, oriented CCW in the local u,v frame
 lo=X-n[:,None]*9;hi=X+n[:,None]*9
 q=np.concatenate([lo,hi,c[:,None]-n[:,None]*9,c[:,None]+n[:,None]*9],axis=1)
 i=np.arange(J);j=(i+1)%J
 f=np.vstack([np.c_[i,j,j+J],np.c_[i,j+J,i+J],np.c_[i,np.full(J,2*J),j],np.c_[i+J,j+J,np.full(J,2*J+1)]])
 return solid(q.reshape(-1,3),(f[None]+np.arange(N)[:,None,None]*(2*J+2)).reshape(-1,3))
def extrude2(poly,z0,z1):
 q=tm.creation.extrude_polygon(poly,z1-z0,engine='earcut');q.vertices[:,2]+=z0
 return solid(q.vertices,q.faces)
def fasteners(diameter=2.6,travel=2.8,pitchA=20.14,pitchB=20.46):
 cuts=[]
 for k,pitch in [('A',pitchA),('B',pitchB)]:
  H=hardware.pose(k)
  for sign in [-1,1]:
   x=sign*pitch*.5;dx=travel*.5
   poly=(LineString([(x-dx,0.),(x+dx,0.)]) if travel>0 else Point(x,0)).buffer(diameter*.5,quad_segs=12)
   cuts.append(extrude2(poly,-11,10).transform(H[:3]))
 return Man.batch_boolean(cuts,md.OpType.Add)
def prep(g):
 t=g.edge
 # Remove sub-degree silhouette jitter. Preserve curvature of the two raised tips.
 g.edge=gaussian_filter1d(median_filter(t,5,mode='wrap'),4.,mode='wrap')
 return g
def test(out='draft',where='fine'):
 P=Path(out);P.mkdir(exist_ok=True,parents=True)
 g=prep(Skin.load(where+'/model.npz'));th=Thickness(g)
 st=time.time()
 m,cache=loft(g,th)
 stats(m,'loft')
 print('loft s',time.time()-st)
 np.savez(P/'cache.npz',**dict(zip(['v','f','t','a','w'],cache)))
 hole=vents('vents/A69_cad.json');stats(hole,'vents')
 cut=m-hole;stats(cut,'shell_cut')
 lock=fasteners();stats(lock,'slots')
 end=cut-lock;stats(end,'with_slots')
 print('time',time.time()-st)
 output=mesh(end)
 print(output.is_volume,output.is_watertight,output.euler_number)
 output.export(P/'proto.stl')
if __name__=='__main__':test()


