"""Final B calibration summary and aperture QA, all world vectors in mm."""
from Bstage import *
from collections import Counter
def table(cad,path):
 fields=['id','x','y','z','ux','uy','uz','vx','vy','vz','nx','ny','nz','du','dv','edge_fit_thickness_mm','edge_fit_views','grade','adjusted','front_frames','validation_old_px','validation_new_px']
 with path.open('w',newline='') as f:
  w=csv.writer(f);w.writerow(fields)
  for r in cad:
   c=r.get('fusion_check',{})
   w.writerow([r['id'],*np.round(sum([r[k] for k in ['center','u','v','n','extents_mm']],[]),6),r['edge_fit_thickness_mm'],len(r['sources']),r['grade'],c.get('accepted',False),c.get('B_observations',0),c.get('before'),c.get('after')])
def summary(name):
 rows=json.load(open(home/(name+'_check.json')))
 cad=json.load(open(home/(name+'_cad.json')))
 table(cad,home/(name+'_cad.csv'))
 X=np.array([r['center'] for r in cad])
 closest=float(np.min(cdist(X,X)+np.eye(len(X))*1e5))
 err=np.array([np.max(abs(np.array([r[k] for k in ['u','v','n']])@np.array([r[k] for k in ['u','v','n']]).T-np.eye(3))) for r in cad])
 assert len(cad)==len(set(q['id'] for q in cad))==69 and max(err)<1e-4 and closest>20
 assert all(len(r['profile_mm'])==60 for r in cad)
 print('min spacing',closest,'basis',max(err),'grades',Counter(r['grade'] for r in cad))
 stats={'n':len(rows),'accepted':sum(r['accepted'] for r in rows),'min_spacing_mm':closest,'basis_error':float(max(err)),'grades':dict(Counter(r['grade'] for r in cad))}
 for label,subset in [('all',rows),('central',[r for r in rows if r['id']>=64])]:
  result=[]
  for part in ['total','interior','exterior']:
   e=np.array([[v['old'],v['new'] if r['accepted'] else v['old']] for r in subset for v in r['check'] if int(v['key'][-2:])%10==6 and (part=='total' or (part=='exterior')==(v['key'][:3]>='221'))])
   if not len(e):continue
   m=np.mean(e,axis=0)
   print(label,part,len(e),np.round(m,4))
   result.append(dict(subset=part,n=len(e),old_px=float(m[0]),new_px=float(m[1])))
  stats[label]=dict(n=len(subset),holdout=result,accepted=sum(r['accepted'] for r in subset),B_views=sum(r['B_observations'] for r in subset))
 (home/(name+'_summary.json')).write_text(json.dumps(stats,indent=2))
 return stats
def image_qa(cams,cad,groups,tag):
 qdir=home/'qaflip';qdir.mkdir(exist_ok=True)
 for g in groups:
  keys=[k for k in sorted(cams) if k.startswith(str(g)+'/') and int(k.split('/')[1])%10==6]
  for key in keys[::2]:
   cam=Camera(key,cams[key])
   im=cv.imread(str(home.parent/'source'/(key+'.jpg')))
   x,y,w,h=json.loads((home/'obs'/(key+'.json')).read_text())['bounds']
   for rec in cad:
    p=np.array(rec['center']);n=np.array(rec['n'])
    cos=unit(cam.center-p)@n
    if cos<.3:continue
    Q=np.array(rec['profile_mm'])@np.array([rec['u'],rec['v']])
    for f,color in [(1,(70,250,100)),(-1,(0,190,255))]:
     uv=np.rint(cam.project(Q+p+(f*1.75-.18)*n)).astype(int)
     cv.polylines(im,[uv],True,color,1,cv.LINE_AA)
    xo,yo=np.rint(cam.project(p)[0]).astype(int)
    color=(255,210,40) if rec['id']>=64 else (255,255,255)
    cv.putText(im,str(rec['id']),(xo-9,yo+5),0,.48,(15,15,15),2,cv.LINE_AA)
    cv.putText(im,str(rec['id']),(xo-9,yo+5),0,.48,color,1,cv.LINE_AA)
   view=im[y:y+h,x:x+w]
   cv.imwrite(str(qdir/(tag+'_'+key.replace('/','_')+'.jpg')),view,[1,94])
if __name__=='__main__':summary(sys.argv[1])
