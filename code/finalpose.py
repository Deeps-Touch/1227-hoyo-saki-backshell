"""Package pose solutions from the 450-frame joint pass and the separately calibrated partial circle."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from tables import *
import geo
def final(target):
 D=Path(target);D.mkdir(exist_ok=True,parents=True)
 base=Path('bridge04/tables');partial=Path('compare/partial/group223')
 src=D/'disk';src.mkdir(exist_ok=True)
 C=json.load(open(base/'cameras.json'));C.update(json.load(open(partial/'disk_cameras.json')))
 info=json.load(open(base/'fit.json'));info['groups'].append({'group':'223'})
 (src/'fit.json').write_text(json.dumps(info,indent=1))
 (src/'cameras.json').write_text(json.dumps(C))
 shutil.copyfile(base/'tag_xyz.json',src/'tag_xyz.json')
 table(src,src,D/'tables')
 out=json.load(open(D/'tables/cameras.json'))
 override=json.load(open('check.55/aligned221.json'))
 override.update(json.load(open(partial/'cameras.json')))
 files=dict(zip(('221','222','223'),['check.55/221.json','vents/Bfull222_direct.json','compare/partial/group223/transform.json']))
 xf={}
 for group,path in files.items():
  row=json.load(open(path));Q,T=np.array(row['R']),np.array(row['t'])
  xf[group]=dict(R=Q.tolist(),t=T.tolist(),source=path,convention='X_A = R @ X_B + t; mm')
  for k,c in out.items():
   if k[:3]!=group:continue
   u=np.array(c['R'])@Q.T;v=np.array(c['t'])-u@T
   if k in override:
    assert np.allclose(u,override[k]['R'],atol=2e-7) and np.allclose(v,override[k]['t'],atol=1e-5)
   c.update(R=u.tolist(),t=v.tolist())
 assert len(out)==456
 assert all(c.get('n') or c.get('rings',0)>4 or c.get('vents',0)>8 for k,c in out.items())
 (D/'cameras.json').write_text(json.dumps(out))
 (D/'transforms.json').write_text(json.dumps(xf,indent=2))
 cam=geo.camdata(D/'cameras.json');geo.camdata=lambda:cam
 geo.contact()
if __name__=='__main__':final(sys.argv[1])
