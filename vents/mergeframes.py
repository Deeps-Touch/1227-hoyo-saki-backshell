from triangulate import *
from register import rigid
def get_calib():
 return json.loads((home.parent/'pose_next'/'cameras.json').read_text())
def read_transform(g):
 return json.loads((home/('B'+str(g)+'_to_A.json')).read_text())
def align_cameras(rows,R,t):
 result={}
 for k,v in rows.items():
  M=np.array(v['R'])@np.asarray(R).T
  y=np.array(v['t']).ravel()-M@t
  result[k]=dict(v,R=M.tolist(),t=y.tolist())
 return result
def compose(groups):
 cams=get_calib()
 out={}
 for g in groups:
  g=str(g);raw={k:v for k,v in cams.items() if k.startswith(g+'/')}
  T=read_transform(g)
  out.update(align_cameras(raw,T['R'],T['t']))
 return out
def overlay(cams,keys,recs):
 X=np.array([o['center'] for o in recs]);N=np.array([o['n'] for o in recs])
 for key in keys:
  cam=Camera(key,cams[key])
  im=cv.imread(str(home.parent/'source'/(key+'.jpg')))
  x,y,w,h=json.loads((home/'obs'/(key+'.json')).read_text())['bounds']
  for i,r in enumerate(recs):
   cos=unit(cam.center-X[i])@N[i]
   if cos<.22:continue
   Q=np.array(r['profile_mm'])@np.array([r['u'],r['v']])
   for f,color in [(1,(65,250,90)),(-1,(5,210,255))]:
    uv=np.rint(cam.project(Q+X[i]+(f*1.75-.18)*N[i])).astype(int)
    cv.polylines(im,[uv],True,color,1,cv.LINE_AA)
   xo,yo=np.rint(cam.project(X[i])[0]).astype(int)
   color=(255,180,30) if r['id']>=64 else (255,255,255)
   cv.putText(im,str(r['id']),(xo-10,yo+5),0,.48,(20,20,20),2,cv.LINE_AA)
   cv.putText(im,str(r['id']),(xo-10,yo+5),0,.48,color,1,cv.LINE_AA)
  view=im[y:y+h,x:x+w]
  cv.imwrite(str(home/'qa'/('Bproj_'+key.replace('/','_')+'.jpg')),view,[1,94])
if __name__=='__main__':
 cams=compose(sys.argv[1:]);cad=json.load(open(home/'A69_cad.json'))
 (home/'B_cameras_A.json').write_text(json.dumps(cams))
 overlay(cams,list(cams)[::18],cad)
