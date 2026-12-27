from edgefitC import *
from scipy.spatial.transform import Rotation
def loaddata(i,groups):
 pieces=[]
 for g in groups:
  f=Bcache/str(g)/('%03d.npz'%i)
  if not f.exists():continue
  with np.load(f) as v:pieces.append({k:v[k] for k in ['keys','gray','cos']})
 if not pieces:return
 return {k:np.concatenate([p[k] for p in pieces]) for k in pieces[0]}
def take(data,ix):
 return {k:z[ix] for k,z in data.items()}
def holdout(data):
 selection=np.arange(len(data['keys']))
 choose=np.array([int(k.split('/')[1])%5==1 for k in data['keys']])
 training=selection[~choose];test=selection[choose]
 if len(training)>192:
  rng=np.random.default_rng(1234)
  training=np.sort(rng.choice(training,192,replace=False))
 return take(data,training),take(data,test)
def evaluate(cameras,original,candidate,data):
 # Held-out views only. Absolute distances in pixels to the closest observed image edge.
 P0=np.array(original['center'])
 out=[]
 for key,g,co in zip(data['keys'],data['gray'],data['cos']):
  c=cameras[key]
  u0=np.rint(c.project(P0)[0])-70
  edge=cv.Canny(cv.GaussianBlur(g,(5,5),.7),8,21,L2gradient=True)
  D=cv.distanceTransform(255-edge,cv.DIST_L2,cv.DIST_MASK_PRECISE)
  d=[]
  for r in [original,candidate]:
   X=np.array(r['center']);N=np.array(r['n'])
   contour=np.array(r['profile_mm'])@np.stack([r['u'],r['v']])
   Q=X+contour+N*(np.sign(co)*1.75-.18)
   uv=(c.project(Q)-u0).astype(np.float32)
   v=cv.remap(D,uv[:,None,:],None,cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT,borderValue=5)
   d.append(float(np.mean(np.minimum(v,5.))))
  out.append(dict(key=str(key),old=d[0],new=d[1]))
 return out
def refine_one(cams,record,groups,axis_constraint=False):
 i=record['id']
 data=loaddata(i,groups)
 if not data:return record,{}
 train,test=holdout(data)
 L=np.stack([record['u'],record['v'],record['n']])
 P=np.array(record['center'])
 item=(i,P,L,[])
 template=np.loadtxt(home/'template_mm.csv',delimiter=',',skiprows=1)
 fit=fitone(cams,item,template,train,axis_constraint=axis_constraint)
 ratio=np.array(fit['ratios'])
 profile=template[::3]*ratio
 h=fit['thickness']
 dual=min(s['views'] for s in fit['stats'])>=6
 stable=dual and 2.8<=h<=4.0 and np.all((ratio>.962)&(ratio<1.046)) and fit['residual']<.8
 candidate=dict(record)
 candidate.update({k:fit[k] for k in ['center','u','v','n','stats','residual','sources']})
 candidate.update(profile_mm=profile.tolist(),extents_mm=np.ptp(profile,axis=0).tolist(),edge_fit_thickness_mm=h if stable else None,profile_fit='fused_edge',grade='dual' if stable else ('dual_uncertain' if dual else 'partial'),status='dual' if stable else ('dual_uncertain' if dual else 'partial'))
 check=evaluate(cams,record,candidate,test)
 row={'id':i,'check':check,'adjustment_mm':float(np.linalg.norm(P-candidate['center'])),'axis_delta_degrees':float(angle(L[2],candidate['n'])),'B_observations':sum(1 for k in data['keys'] if int(k[:3])>=221),'views':int(len(data['keys']))}
 if check:
  dev=[q for q in check if int(q['key'][-2:])%10==1]
  z=np.array([[q['old'],q['new']] for q in dev]) if dev else np.zeros((1,2))
  scores=np.mean(z,axis=0)
  row.update(before=float(scores[0]),after=float(scores[1]))
  use=(scores[1]<scores[0]-.01 and row['adjustment_mm']<3.2)
 else:use=False
 row['axis_constraint']=axis_constraint
 row['validation_n']=sum(1 for q in check if int(q['key'][-2:])%10==1)
 row['test_n']=len(check)-row['validation_n']
 row['accepted']=bool(use)
 final=dict(candidate if use else record)
 final['fusion_check']={k:v for k,v in row.items() if k!='check'}
 return final,row
def run(cams,groups,name,test_ids=None):
 views={k:Camera(k,v) for k,v in cams.items()}
 rows=[];cad=[]
 for rec in base:
  if test_ids and rec['id'] not in test_ids:continue
  r,check=refine_one(views,rec,groups)
  if check['axis_delta_degrees']>4.5 or rec['id']>=64:
   cr,cc=refine_one(views,rec,groups,True)
   if (cc.get('after',999) < check.get('after',999)+.05 or rec['id']>=64) and cc['accepted']:r,check=cr,cc
   elif check['axis_delta_degrees']>5 and rec['id']>=64:r,check=cr,cc
  r['fusion_check']['selected_adjustment_mm']=check['adjustment_mm'] if check['accepted'] else 0.
  r['fusion_check']['selected_axis_delta_degrees']=check['axis_delta_degrees'] if check['accepted'] else 0.
  cad.append(r);rows.append(check)
  print(rec['id'],check['B_observations'],'add',check['accepted'],np.round([check['adjustment_mm'],check['axis_delta_degrees'],check.get('before',0),check.get('after',0)],3),flush=True)
 (home/(name+'_check.json')).write_text(json.dumps(rows))
 (home/(name+'_cad.json')).write_text(json.dumps(cad))
 return cad,rows
if __name__=='__main__':
 groups=[int(g) for g in sys.argv[1].split(',')]
 cams=get_calib();cams.update(compose([g for g in groups if g>=218]))
 run(cams,groups,sys.argv[2],[int(i) for i in sys.argv[3:]])
