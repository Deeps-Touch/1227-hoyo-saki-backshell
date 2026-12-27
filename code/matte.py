"""Trimap segmentation from calibrated shape hypotheses and actual image chroma."""
from geo import *
import time,sys,csv,concurrent.futures as cf
sys.path.insert(0,str(Path('validation/libs').resolve()))
sys.path.insert(0,str(Path('detail').resolve()))
import trimesh as tm,hardware
from embreex import rtcore_scene,mesh_construction
cv.setNumThreads(1)
def parts(path):
 shell=tm.load_mesh(path,process=True)
 extra=list(hardware.located('A').values())+list(hardware.located('B').values())
 return shell,tm.util.concatenate([shell]+extra)
def scene(path):
 shell,merged=parts(path)
 S=rtcore_scene.EmbreeScene()
 model=mesh_construction.TriangleMesh(S,np.asarray(merged.vertices,'f'),np.asarray(merged.faces,'int32'))
 return S,model,len(shell.faces),merged.vertices[::17].copy()
def crop(s,c):
 uv=project(s[-1],c);u,v=(uv.min(0)-24).astype(int);x,y=(uv.max(0)+25).astype(int)
 return max(0,u),max(0,v),min(2752,x),min(4128,y)
def raster(s,c,roi,factor=2):
 S,model,n,V=s
 l,t,r,b=roi;W=r-l;H=b-t
 h,w=round(H/factor),round(W/factor)
 y,x=np.mgrid[:h,:w].astype('f')
 x=l+(x+.5)*(W/w)-.5;y=t+(y+.5)*(H/h)-.5
 K,d,R,T=c
 # Analytic inverse radial distortion (small, no tangential terms)
 x=(x.ravel()-K[0,2])/K[0,0];y=(y.ravel()-K[1,2])/K[1,1]
 a=x*x+y*y
 rr=a
 for _ in range(3):
  z=1/(1+rr*(d[0]+rr*d[1]))
  rr=a*z*z
 ray=np.column_stack((x*z,y*z,np.ones(len(x),'f'))).astype(np.float32)@R.astype(np.float32)
 hit=S.run(np.broadcast_to(np.asarray(center(c),'f'),ray.shape).copy(),ray)
 img=(hit>=0).astype('uint8').reshape(h,w)*255
 hardware_mask=(hit>=n).astype('uint8').reshape(h,w)*255
 return [cv.resize(m,(W,H)) for m in (img,hardware_mask)]
def kernel(d):
 return cv.getStructuringElement(cv.MORPH_ELLIPSE,(d,d))
def process(args):
 k,c=args
 f=target/(k+'.png');f.parent.mkdir(parents=True,exist_ok=True)
 roi=crop(s,c);l,t,r,b=roi
 m,hw=raster(s,c,roi,factor=float(os.environ.get('RASTER','2.1')))
 img=cv.imread('source/'+k+'.jpg');q=img[t:b,l:r]
 B,G,R=cv.split(cv.GaussianBlur(q,(5,5),1.1))
 red=(cv.subtract(R,B)>14)&(cv.subtract(R,G)>7)&(R>47)&(cv.subtract(G,B)>1)
 strong=cv.morphologyEx(red.astype(np.uint8),cv.MORPH_OPEN,kernel(5)).astype(bool)
 nominal=m>=128
 band=cv.dilate(m,kernel(13))>117
 core=cv.erode(m,kernel(11))>143
 # Keep dark attachments, remove neutral through-holes. Never synthesize object RGB.
 keep=(strong&band)|core|((R<=64)&nominal)|(cv.dilate(hw,kernel(5))>105)
 keep=cv.morphologyEx(keep.astype(np.uint8)*255,cv.MORPH_CLOSE,kernel(5))
 keep=cv.morphologyEx(keep,cv.MORPH_OPEN,kernel(3))
 diff=(nominal^(keep>0))
 # edge score compares actual chromatic boundary response to projected outline.
 edge=cv.morphologyEx(m,kernel(3) if False else cv.MORPH_GRADIENT,kernel(3))>120
 region=cv.dilate(edge.astype(np.uint8),kernel(21))>0
 fg=(strong&nominal).sum()/nominal.sum()
 uv=np.zeros(img.shape[:2],np.uint8);uv[t:b,l:r]=keep
 cv.imwrite(str(f),uv,[cv.IMWRITE_PNG_COMPRESSION,2])
 if len(sys.argv)>3 or int(k[-4:])%12==1:
  p=q.copy();p[keep==0]=[95,116,79]
  a=q.copy();a[edge]=[40,230,50]
  z=cv.resize(np.hstack([p,a]),(930,round(p.shape[0]*465/p.shape[1])),interpolation=cv.INTER_AREA)
  cv.imwrite(str(target/('check'+k.replace('/','_')+'.jpg')),z)
 return [k,int(nominal.sum()),int((keep>0).sum()),round(float(diff.sum()/nominal.sum()),5),round(float(fg),5)]
if __name__=='__main__':
 C=camdata(sys.argv[1]);target=Path(sys.argv[2])
 s=scene(os.environ.get('MODEL','draft/pass.stl'));st=time.time()
 keys=sys.argv[3:] or list(C);rows=[]
 with cf.ThreadPoolExecutor(int(os.environ.get('THREADS','4'))) as pool:
  for row in pool.map(process,[(k,C[k]) for k in keys]):
   rows.append(row)
   if len(rows)%25==0:print(len(rows),round(time.time()-st,1),row,flush=True)
 with open(target/('test.csv' if len(sys.argv)>3 else 'profiles.csv'),'w',newline='') as f:
  w=csv.writer(f);w.writerow(['frame','projected_area_px','segmented_px','changed_mask_fraction','plastic_color_inside']);w.writerows(rows)
 print(len(rows),'elapsed',round(time.time()-st,2))
