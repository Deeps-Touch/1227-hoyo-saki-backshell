"""Audit the final camera bundle against every marker corner, in the original disk coordinate frame."""
from geo import *
import csv,shutil
def table(base,source,output):
 inp=Path(base);out=Path(output);out.mkdir(exist_ok=True,parents=True)
 C=camdata(Path(source)/'cameras.json');J=json.load(open(Path(source)/'cameras.json'));tg=json.load(open(inp/'tag_xyz.json'))
 info=json.load(open(inp/'fit.json')); rows=[];summaries=[];all_res=[]
 for original in info['groups']:
  g=original['group'];keys=[k for k in C if k[:3]==g]
  if not keys:continue
  rec=original.copy()
  A=np.array([J[k]['angle'] for k in keys]);A-=A[0]
  gaps=np.diff(np.r_[A,360])
  E=[];counts=[];obs=[]
  for name,angle,step in zip(keys,A,gaps):
   d=json.load(open('source/'+name+'.json'))
   if g=='223' and 'board'==J[name].get('method') and Path('compare/partial/group223/obs/'+name[4:]+'.json').exists():d['tags']=json.load(open('compare/partial/group223/obs/'+name[4:]+'.json'))['detected']
   e=[]
   for tag,uv in d['tags'].items():
    if tag not in tg:continue
    errs=np.linalg.norm(project(tg[tag],C[name])-uv,axis=1)
    for j,v in enumerate(errs):all_res.append([name,tag,j,round(float(v),5)])
    e.extend(errs)
   E.extend(e);j=J[name];j['n']=len(e)//4;counts.append(j['n'])
   j['err']=float(np.median(e)) if len(e) else None
   if j.get('ring_px') is not None:obs.append(j['ring_px'])
   j['angle']=float(angle)
   rows.append([g,name[4:],round(angle,5),round(az(C[name]),5),round(step,5),j['n'],round(j['err'],4) if e else '',j.get('rings',''),round(j['ring_px'],4) if j.get('ring_px') is not None else '',j.get('method','tags'),int(name==keys[-1]),j.get('vents',''),round(j['vent_px'],4) if j.get('vent_px') is not None else ''])
  K,d,R,T=C[keys[0]];o=-R.T@T;steps=gaps[:-1]
  rec.update(n=len(keys),dip=float(-np.degrees(np.arcsin(R[2,2]))),lens_px=float(K[0,0]),z_mm=float(o[2]),radius_mm=float(np.linalg.norm(o[:2])),step_mean=float(np.mean(steps)),step_median=float(np.median(steps)),step_min=float(np.min(steps)),step_max=float(np.max(steps)),span=float(A[-1]),remainder=float(gaps[-1]),median_px=float(np.median(E)) if E else None,p95_px=float(np.percentile(E,95)) if E else None,first_azimuth=float(az(C[keys[0]])),no_tag_frames=counts.count(0),ring_residual_median_px=float(np.median(obs)) if obs else None)
  print(g,len(keys),'tilt',round(rec['dip'],3),'span',round(A[-1],3),'step',round(steps.mean(),3),'tags missing',counts.count(0),'median',round(rec['median_px'] or 0,3))
  summaries.append(rec)
 info['groups']=summaries
 (out/'fit.json').write_text(json.dumps(info,indent=1));(out/'cameras.json').write_text(json.dumps(J));shutil.copyfile(inp/'tag_xyz.json',out/'tag_xyz.json')
 for file,header,data in [('frames','group frame from_first_deg camera_azimuth_deg next_gap_or_remainder_deg ntags median_px common_rings ring_median_px method to_start matched_apertures median_aperture_px',rows),('corners','frame tag corner residual_px',all_res)]:
  with open(out/(file+'.csv'),'w',encoding='utf-8-sig',newline='') as f:
   w=csv.writer(f);w.writerow(header.split());w.writerows(data)
if __name__=='__main__':table(*sys.argv[1:])

