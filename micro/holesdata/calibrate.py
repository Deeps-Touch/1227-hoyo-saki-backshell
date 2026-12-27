"""Verify original-millimetre slot coordinates on actual print STL meshes."""
from sections import *
from extent import ranges
import csv
NAMES={**{k+'-'+p:k+'/'+p for k in ('v1','v2') for p in ('back','light','solid','strip','mark')},'v2-balance':'balanced/light','v3-back':'v3final/back'}
SLOTS={'v1-solid':False,'v1-mark':False,'v2-solid':False,'v2-mark':False}
XMAX=14.2
YMIN=-4.5
YMAX=6.5
PITCH={'A':20.14,'B':20.46}
ZMID=-1.749
ref=lambda n:'v1' if n.startswith('v1') else 'v2'
def raw(v,n=6):return round(float(v),n)
def arr(v,n=6):return np.round(np.asarray(v),n).tolist()
def ric(s,x):
 q=values(s,0,x,1)
 rim=q[(q<-5)&(q>-13)]
 assert len(rim)==1,(x,q)
 return -float(rim[0])
def printpoint(H,x,y,z):
 return (H[:,3]+H[:,:3]@np.array([x,y,z])).tolist()
def stats1d(x):
 return np.quantile(x,[0,.5,1]).round(7).tolist()
def measure(q,K,k,has_slots):
 H=np.array(K[k]);P=PITCH[k]
 s=section(q,2,ZMID)
 side=values(s,1,0,0)
 side=side[abs(side)<14.1]
 xs=np.array([-P/2.,0.,P/2.])
 e=[ric(s,x) for x in xs]
 xlist=np.arange(-15,15.001,.5)
 E=np.array([ric(s,x) for x in xlist])
 maxerr=0
 exact=np.unique(s[((s[:,:,1]<-5.)&(s[:,:,1]>-13.))][:,0])
 exact=np.r_[exact[(exact>-XMAX)&(exact<XMAX)],-XMAX,XMAX]
 direct=np.array([ric(s,t+1e-7) for t in exact])
 maxerr=max(abs(direct-np.interp(exact,xlist,E)))
 record={'E':arr(e),'x':arr(xs),'x_hits':arr(side),'min_rim':raw(direct.min()),'max_rim':raw(direct.max()),'interp_max_error':raw(maxerr)}
 if has_slots:
  assert len(side)==4,side
  rawpitch=side[2:].mean()-side[:2].mean()
  assert abs(rawpitch-P)<.003
  cutsx=[]
  for xp in xs[[0,2]]:
   yc=values(s,0,xp,1);yc=yc[abs(yc)<5]
   assert len(yc)==2 and np.max(abs(yc-[-1.3,1.3]))<.003
   cutsx.append(yc)
  lengths=np.diff(side.reshape(2,2),axis=1).ravel()
  assert np.max(abs(lengths-5.4))<.003
  record.update(pitch=raw(rawpitch),length=arr(lengths),width=arr(np.diff(cutsx,axis=1).ravel()),y_hits=arr(cutsx))
 else:
  assert not len(side)
 # Sample both faces. Exclude the original bores and subpixel grazes around their edges.
 x,y,ext,inside=ranges(q,.05)
 check=(abs(x)<=XMAX+1e-7)&(y>=YMIN-1e-7)&(y<=YMAX+1e-7)
 if has_slots:
  check &= np.hypot(np.maximum(0,np.abs(np.abs(x)-P*.5)-1.4),y)>1.34
 err=abs(inside[check]+3.498)
 record.update(samples=int(check.sum()),max_abs_outer=raw(np.max(abs(ext[check]))),max_abs_inner=raw(np.max(err)),thickness=stats1d(ext[check]-inside[check]))
 assert record['max_abs_outer']<.025 and record['max_abs_inner']<.025
 return record,arr(E,5)
def main():
 root=ROOT/'atlas/site/print/models'
 parts=json.loads((root/'parts.json').read_text(encoding='utf-8-sig'))
 mobile=dict(unit='mm',z=ZMID,thickness=3.498,length=5.4,width=2.6,travel=2.8,
  bounds=dict(xMax=XMAX,yMin=YMIN,yMax=YMAX,gap=2.),profileX0=-15,profileDX=.5,
  sides={},series={},reference={'v1':'v1','v2':'v2','v3':'v2'})
 audit={};dat=None
 for n,path in NAMES.items():
  p,d,sha=load(path)
  if n in parts:assert parts[n]['stl']==sha,n
  if dat is None:dat=d
  assert np.array_equal(d['A'],dat['A']) and np.array_equal(d['B'],dat['B'])
  audit[n]=rec=dict(source=path+'.stl',sha256=sha,reference=ref(n),has_slots=SLOTS.get(n,True))
  for k,pitch in PITCH.items():
   H=np.array(d[k]);q=local(p,H)
   R=H[:,:3]
   assert np.max(abs(R.T@R-np.eye(3)))<1e-8
   vals,curve=measure(q,d,k,rec['has_slots']);rec[k]=vals
   if n=='v1-back':
    mobile['sides'][k]=dict(matrix=H.tolist(),det=int(round(np.linalg.det(R))),pitch=pitch,centers=arr([printpoint(H,x,0,0) for x in [-pitch/2,pitch/2]],8))
   if n in ('v1-back','v2-back'):
    v=mobile['series'].setdefault(ref(n),{})
    e0,e,e1=vals['E']
    v[k]=dict(edge=e,edgeMinus=e0,edgePlus=e1,profile=curve,minEdge=vals['min_rim'])
   else:
    base=mobile['series'][ref(n)][k]
    diff=np.max(abs(np.array(curve)-base['profile']))
    vals['profileDifferenceFromBack']=raw(diff)
    assert diff<.015
  print(n,*[rec[k]['E'] for k in 'AB'],max(rec[k]['max_abs_inner'] for k in 'AB'),flush=True)
 for path,content,indent in [('holes.json',mobile,None),('holes_audit.json',audit,2)]:
  (D/path).write_text(json.dumps(content,indent=indent,ensure_ascii=False,allow_nan=False,separators=(',',':') if indent is None else None),encoding='utf8')
 print('max-interp',max(m[k]['interp_max_error'] for m in audit.values() for k in 'AB'))
 print('min edge',min(m[k]['min_rim'] for m in audit.values() for k in 'AB'))
 print('samples',sum(m[k]['samples'] for m in audit.values() for k in 'AB'))
 print('max deviation',max(max(m[k]['max_abs_inner'],m[k]['max_abs_outer']) for m in audit.values() for k in 'AB'))
if __name__=='__main__':main()
