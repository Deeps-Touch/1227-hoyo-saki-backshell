from shifted import *
def gather(cad,data,add):
 holes=cad|add
 rays={j:[] for j in add}
 for cam,meas,_ in data.values():
  for j,(uv,poly) in meas.items():rays[j].append((cam,uv,poly,1.,'interior'))
 poses=json.load(open(home.parent/'pose'/'cameras.json'))
 for serial in [22,23,24,25]:
  key='214/%04d'%serial
  c=Camera(key,poses[key])
  vents=json.load(open(home/'obs'/(key+'.json')))['vents']
  for j in [64,65]:
   pt=c.project(add[j]['center'])[0]
   v=min(vents,key=lambda q:np.linalg.norm(q['p']-pt))
   if np.linalg.norm(v['p']-pt)<9 and v['q']>.025:
    rays[j].append((c,np.array(v['p']),v['poly'],.7,'turntable'))
 for serial,marks in external.items():
  key='226/%04d'%serial
  assigned=remap(marks)
  if serial==12:assigned.update({69:(201,1037),55:(281,1117),49:(490,1092),38:(714,1023),12:(736,85),17:(506,18)})
  if serial==11:assigned.update({69:(206,1244)})
  if serial==3:pass
  c=estimate(key,assigned,holes)
  path=home.parent/'source'/(key+'.jpg')
  image=cv.imread(str(path))
  for j,loc in assigned.items():
   if j not in rays:continue
   # The exterior is an independent agreement check. Hand annotations have lower weight than segmented contours.
   pt=np.array(loc,dtype=float)*2752/900
   residual=np.linalg.norm(c.project(add[j]['center'])[0]-pt)
   if residual<35:rays[j].append((c,pt,None,.09,'exterior'))
 return rays
def solve_extra(cad,data,add):
 rays=gather(cad,data,add)
 points=np.array([q['center'] for q in (cad|add).values()])
 result={}
 template=np.loadtxt(home/'template_mm.csv',delimiter=',',skiprows=1)
 for j,obs in rays.items():
  # Least-squares in ray-normal coordinates. Use low weight for exterior manual centers.
  C=np.array([c.center for c,uv,poly,w,src in obs]);D=np.array([c.rays(uv)[0] for c,uv,poly,w,src in obs])
  A=np.eye(3)-D[:,:,None]*D[:,None,:]
  weights=np.array([w for c,uv,poly,w,src in obs])
  A*=weights[:,None,None]
  p=np.linalg.solve(A.sum(0),np.einsum('ijk,ik->j',A,C))
  L=normal(p,points)
  harmonics=[];mags=[]
  err=[]
  evidence=[]
  for c,uv,poly,w,src in obs:
   delta=np.linalg.norm(c.project(p)[0]-uv)
   evidence.append(dict(key=c.key,point=uv.tolist(),method=src,residual_px=round(float(delta),3)))
   if poly is None:continue
   err.append(delta)
   V=ray_intersection(c,poly,p,L)
   m,h=harmonic2d(V)
   if 5.85<m<8.3 and abs(h[2])>.64:
    harmonics.append(h[2]);mags.append(m)
  if not len(harmonics):raise ValueError(j)
  a=np.angle(np.mean(harmonics))/3.
  u=np.array([np.cos(a),np.sin(a)])@L[:2];n=L[2];v=np.cross(n,u)
  scale=np.clip(np.median(mags)/7.327,.975,1.035)
  profile=template[::3]*scale
  print(j,'pose',np.round((p-T)@B.T,2),'n',np.round(n@B.T,2),'mederr',round(np.median(err),2),'alpha',round(float(np.degrees(a)),1),'spread',round(float(np.rad2deg(np.std(np.angle(np.array(harmonics)*np.exp(-3j*a)))/3)),2),'views',len(obs))
  result[j]=dict(id=j,center=p.tolist(),u=u.tolist(),v=v.tolist(),n=n.tolist(),stats=[dict(side=kind,views=sum(r[4]==kind for r in obs)) for kind in ('interior','turntable','exterior')],residual=float(np.median(err)),sources=[r[0].key for r in obs],evidence=evidence,profile_mm=profile.tolist(),extents_mm=np.ptp(profile,axis=0).tolist(),edge_fit_thickness_mm=None,model_wall_prior_mm=3.5,profile_fit='detail_consensus',status='detail',grade='detail')
 return result
def pack(cad,extra):
 total=cad|extra
 for r in total.values():r['grade']=r['status']
 (home/'A69_cad.json').write_text(json.dumps(list(total.values())))
 with (home/'A69_cad.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['id','x','y','z','ux','uy','uz','vx','vy','vz','nx','ny','nz','du','dv','edge_fit_thickness_mm','views','residual_px','grade'])
  for r in total.values():
   w.writerow([r['id'],*np.round(sum([r[k] for k in ['center','u','v','n','extents_mm']],[]),6),r['edge_fit_thickness_mm'],len(r['sources']),r['residual'],r['grade']])
 x=np.array([r['center'] for r in total.values()])
 print('min distance',round(np.min(cdist(x,x)+np.eye(len(x))*1000),3))
 return total
def overlay(data,total):
 for cam,_,_ in data.values():
  im=cv.imread(str(home.parent/'source'/(cam.key+'.jpg')))
  for j,r in total.items():
   p=np.array(r['center']);u=np.array(r['u']);v=np.array(r['v'])
   profile=np.array(r['profile_mm'])
   X=p+profile@np.stack((u,v))
   uv=np.rint(cam.project(X)).astype(int)
   color=(60,235,145) if j<64 else (35,225,250)
   cv.polylines(im,[uv],True,color,2,cv.LINE_AA)
   xo,yo=np.rint(cam.project(p)[0]).astype(int)
   cv.putText(im,str(j),(xo-18,yo+11),0,1.,(20,20,20),5,cv.LINE_AA)
   cv.putText(im,str(j),(xo-18,yo+11),0,1.,color,2,cv.LINE_AA)
  cv.imwrite(str(home/'qa'/('A69_'+cam.key[-4:]+'.jpg')),cv.resize(im,(1376,2064),interpolation=cv.INTER_AREA),[1,94])
if __name__=='__main__':
 cad={r['id']:r for r in json.load(open(home/'A_cad.json'))}
 data=calibrate(cad); add=multi_solve(data,cad)
 extra=solve_extra(cad,data,add);total=pack(cad,extra)
 overlay(data,total)
