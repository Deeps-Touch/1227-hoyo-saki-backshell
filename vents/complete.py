"""Non-destructive incremental vent fusion for the Hoyo turntable project.
  python -B vents/complete.py [--check | --self-test | --replay-test]
  Exit 0: published, check, or test passed. 10: nothing new. 20: rejected or invalid.
The source and existing pose files are never modified. Frozen baseline is Bfinal.
"""
import sys,os,json,time,hashlib,argparse,tempfile,traceback,shutil,re
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout,redirect_stderr
from datetime import datetime
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.dont_write_bytecode=True
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
if (ROOT/'libs').exists():sys.path.append(str(ROOT/'libs'))
if os.environ.get('TAVERN_ROOT'):sys.path.append(str(Path(os.environ['TAVERN_ROOT'])/'libs'))
import numpy as np
import cv2 as cv
import observe,triangulate,register,fullinvert,refine,patches,fusefinal,qafinal
from mergeframes import align_cameras
from scipy.spatial.distance import cdist
cv.setNumThreads(1)
class Rejected(Exception):pass
def require(ok,why):
 if not ok:raise Rejected(why)
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def dump(p,d):Path(p).write_text(json.dumps(d,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf-8')
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(Path(p).read_bytes())
def group_rows(cams,g):return {k:v for k,v in sorted(cams.items()) if k.startswith(str(g)+'/')}
def counts(rows):return dict(sorted(Counter(k[:3] for k in rows).items()))
def frozen_files():
 out=[]
 for mask in ('Bfinal*','Bpair*','A69*','B*221*','B*222*','qaflip/*221*','qaflip/*222*','obs/221/*','obs/222/*','Bcache/221/*','Bcache/222/*'):
  out.extend(p for p in HERE.glob(mask) if p.is_file() and not p.name.startswith('Bcomplete_'))
 out+=list((ROOT/'check.55').glob('*.json'))
 return {str(p):sha(p) for p in sorted(set(out))}
def existing_group(g):
 path=ROOT/'source'/str(g)
 return sorted(p.stem for p in path.glob('????.json') if re.fullmatch(r'\d{4}',p.stem) and p.with_suffix('.jpg').exists())
def vec_check(rows):
 for key,v in rows.items():
  require(re.fullmatch(r'2[12][0-9]/[0-9]{4}',key),f'bad key {key}')
  R=np.array(v['R'],float);t=np.array(v['t'],float).reshape(3);K=np.array(v['K'],float)
  require(R.shape==(3,3) and K.shape==(3,3) and np.all(np.isfinite(np.r_[R.ravel(),t,K.ravel(),v['dist']])),f'nonfinite camera {key}')
  require(abs(np.linalg.det(R)-1)<1e-5 and np.linalg.norm(R.T@R-np.eye(3))<1e-5,f'nonrigid matrix {key}')
  require(K[0,0]>0 and K[1,1]>0,f'invalid lens {key}')
def check_baseline():
 fixed=read(HERE/'Bfinal_aligned.json')
 fixed_t=read(HERE/'Bfinal_transforms.json')
 require(len(fixed)==456 and len(group_rows(fixed,223))==6,'Bfinal baseline is incomplete')
 require(group_rows(fixed,221)==group_rows(read(ROOT/'check.55'/'aligned221.json'),221),'221 frozen check.55 mismatch')
 for g,p in [('221',ROOT/'check.55'/'221.json'),('222',HERE/'Bfull222_direct.json')]:
  tag=read(p)
  require(all(np.allclose(fixed_t[g][a],tag[a],atol=1e-9,rtol=0) for a in ['R','t']),g+' frozen transform mismatch')
 require(len(read(HERE/'Bfinal_cad.json'))==69,'incomplete Bfinal hole table')
 vec_check(fixed)
 return fixed,fixed_t
class RunRoot:
 """Keep imported algorithms' writes in the run directory, and read source only from the project root."""
 parent=ROOT
 def __init__(self,work):self.work=work
 def __truediv__(self,s):return self.work/s
def bind(work):
 for m in (triangulate,register,fullinvert,refine,patches,fusefinal,qafinal):m.home=RunRoot(work)
 for f in ['A_validated.json','A69_cad.json','template_mm.csv']:
  shutil.copyfile(HERE/f,work/f)
def obs(work,rows):
 """Copy validated detections or extract fresh observations privately. Never call batch.py."""
 def one(k):
  src=ROOT/'source'/(k+'.jpg');meta=read(src.with_suffix('.json'))
  require(src.exists() and src.stat().st_size>10000,k+' source unavailable')
  require(meta.get('shape')==[2752,4128] and str(meta['num'])==k[-4:] and str(meta['group'])==k[:3],k+' source metadata mismatch')
  dst=work/'obs'/(k+'.json');dst.parent.mkdir(exist_ok=True,parents=True)
  if dst.exists():return
  old=HERE/'obs'/(k+'.json')
  if old.is_file() and old.stat().st_mtime>=src.stat().st_mtime:
   try:
    d=read(old)
    if d['group']==k[:3] and d['frame']==k[-4:] and d['dimension']==[2752,4128] and 'rings' in d and 'vents' in d:
     dst.write_text(json.dumps(d));return
   except (OSError,ValueError,KeyError):pass
  frame=cv.imread(str(src));require(frame is not None and frame.shape[:2]==(4128,2752),k+' unreadable frame')
  d=observe.detect(frame);d.update(group=k[:3],frame=k[-4:],dimension=[2752,4128])
  dst.write_text(json.dumps(d))
 with ThreadPoolExecutor(3) as pool:list(pool.map(one,rows))
def median90(arr):
 require(len(arr)>0,'empty control sample')
 p=np.percentile(arr,[50,90])
 return dict(n=len(arr),median=float(p[0]),p90=float(p[1]))
def solve_group(work,raw,g):
 g=str(g);rows=group_rows(raw,g);n=len(rows)
 require(n>=24,'fewer than 24 calibrated images');vec_check(rows)
 metadata=[read(ROOT/'source'/(k+'.json')) for k in rows]
 good=sum(len(v.get('tags',{}))>=2 for v in metadata)
 # Robustness against interpolation across missing-tag arcs. Require at least 70% usable multi-tag images.
 require(good>=.70*n,'too many frames without multiple turntable tags')
 errors=[float(v['err']) for v in rows.values() if v.get('n',0)>=2 and v.get('err') is not None]
 require(len(errors)>=.6*n and np.median(errors)<2.,'high or missing calibration residual')
 # match objects in the same group only, no implicit sharing of 222's transform.
 obs(work,rows)
 T=fullinvert.observations(g,rows)
 require(T and 'rings' in T['estimates'],'no independently matched marker set')
 rawtracks=read(work/('Bfull'+g+'_tracks.json'))
 ref={r['id']:r for r in read(work/'A_validated.json')['rings']}
 marks=T['estimates']['rings']['matches']
 require(len(marks)>=8,'fewer than eight 3D marker matches')
 X=np.array([rawtracks['rings'][m['src_id']]['center'] for m in marks])
 Y=np.array([ref[m['dst_id']]['center'] for m in marks])
 require(np.linalg.svd(X-X.mean(0),compute_uv=False)[1]/np.sqrt(len(X))>=12,'control markers too localized')
 loo=[]
 for i in range(len(X)):
  sel=np.arange(len(X))!=i
  R,t=register.rigid(X[sel],Y[sel]);loo.append(np.linalg.norm(R@X[i]+t-Y[i]))
 lm=median90(loo)
 require(lm['median']<=.9 and lm['p90']<=1.6,'leave-one-out 3D marker mismatch')
 direct=refine.refine([g],T,rows);R=np.array(direct['R']);t=np.array(direct['t'])
 require(abs(np.linalg.det(R)-1.)<1e-6 and np.isfinite(t).all(),'improper transform')
 require(direct['markers']>=8 and direct['observations']>=30,'insufficient 2D support')
 require(direct['median_px']<=1.8 and direct['p90_px']<=3.8,'marker reprojection mismatch')
 # Validate direct transform against independently triangulated aperture centers, using unique nearest neighbours.
 b=rawtracks['vents'];B=[i for i in register.select(b,'vents') if b[i]['high']>=4]
 require(len(B)>=12,'insufficient independent holes')
 P=np.array([b[i]['center'] for i in B])@R.T+t
 D=cdist(P,patches.X);j=np.argmin(D,axis=1);d=D.min(axis=1)
 ok=np.where((d<5)&(np.argmin(D,axis=0)[j]==np.arange(len(B))))[0]
 vr=median90(d[ok])
 require(vr['n']>=12 and vr['n']>=.55*len(B),'insufficient unique aperture overlap')
 require(vr['median']<=2.1 and vr['p90']<=3.8,'inconsistent aperture positions')
 rm=median90(np.linalg.norm(X@R.T+t-Y,axis=1))
 require(rm['median']<=1.1 and rm['p90']<=1.9,'direct transform moved away from triangulated markers')
 metrics={'tag_px':median90(errors),'loo_mm':lm,'marker_mm':rm,'hole_mm':vr,'hole_candidates':len(B),
          'marker_direct':{k:direct[k] for k in ('markers','observations','median_px','p90_px')}}
 dump(work/('Bfull'+g+'_direct.json'),direct);dump(work/('Bfull'+g+'_metrics.json'),metrics)
 result=dict(R=R.tolist(),t=t.tolist(),method='independent 3D marker + 2D reprojection',basis='pose_next/cameras.json',convention='X_A = R @ X_B + t',metrics=metrics)
 return align_cameras(rows,R,t),result
def candidate_check(work,cameras,groups,oldcad,replay=False):
 # The A69 geometry is the immutable projection origin for pixel patches, even when the previous accepted solution is newer.
 obs(work,cameras)
 cache=work/'cache';cache.mkdir(exist_ok=True)
 patches.Bcache=cache;fusefinal.Bcache=cache
 try:
  if replay:
   # Reproduce the previous run exactly, including its two earlier archived patch entries.
   # A production run always regenerates strictly isolated per-group observations and patches.
   fusefinal.Bcache=HERE/'Bcache'
   require(fusefinal.Bcache.is_dir(),'frozen Bcache not found')
  else:
   for g in groups:patches.prepare_views(cameras,g)
  cad,checks=fusefinal.run(cameras,groups,'proposed')
  vcam={k:triangulate.Camera(k,v) for k,v in cameras.items()}
  oldmap={r['id']:r for r in oldcad}
  chosen=[];pairs=[];quality=[]
  for ref,r,trial in zip(patches.base,cad,checks):
   i=ref['id'];prev=oldmap[i]
   require(i==trial['id']==r['id'],'hole identifier mismatch')
   data=fusefinal.loaddata(i,groups)
   _,held=fusefinal.holdout(data)
   original=fusefinal.evaluate(vcam,ref,prev,held)
   proposal=fusefinal.evaluate(vcam,ref,r,held)
   require([q['key'] for q in original]==[q['key'] for q in proposal],'conflicting validation keys')
   compare=[dict(key=a['key'],old=a['new'],new=b['new']) for a,b in zip(original,proposal)]
   dev=[q for q in compare if q['key'].endswith('1')]
   test=[q for q in compare if q['key'].endswith('6')]
   before=float(np.mean([q['old'] for q in dev])) if dev else None
   after=float(np.mean([q['new'] for q in dev])) if dev else None
   shift=float(np.linalg.norm(np.subtract(r['center'],prev['center'])))
   turn=float(triangulate.angle(np.array(prev['n']),np.array(r['n'])))
   # Guard against exchanging opposite or neighbouring surfaces in poorly constrained cases.
   use=bool(dev and test and after+.01<before and shift<3.2 and turn<15.)
   row=dict(id=i,check=compare,adjustment_mm=shift,axis_delta_degrees=turn,
            selected_adjustment_mm=shift if use else 0.,selected_axis_delta_degrees=turn if use else 0.,
            B_observations=trial['B_observations'],views=trial['views'],validation_n=len(dev),test_n=len(test),
            before=before,after=after,accepted=use)
   final=dict(r if use else prev)
   final['fusion_check']={k:v for k,v in row.items() if k!='check'}
   chosen.append(final);pairs.append(row)
   quality.extend([(q['key'][:3],q['old'],q['new'] if use else q['old']) for q in test])
  require(len(chosen)==69 and len(quality)>0,'incomplete comparison')
  for q in chosen:
   A=np.array([q[k] for k in ('u','v','n')]);P=np.array(q['profile_mm'])
   require(np.isfinite(np.asarray(q['center'])).all() and np.linalg.det(A)>.9999 and np.isfinite(P).all(),'nonfinite CAD or reversed frame')
   require(P.shape==(60,2) and cv.contourArea(P.astype(np.float32),oriented=True)>0,'invalid cross section')
  dump(work/'Bcomplete_cad.json',chosen);dump(work/'Bcomplete_check.json',pairs)
  stats=qafinal.summary('Bcomplete')
  stats['by_group']={}
  for g in groups:
   q=np.array([[a,b] for k,a,b in quality if k==str(g)])
   if not len(q):continue
   stats['by_group'][str(g)]=dict(n=len(q),old_px=float(q[:,0].mean()),new_px=float(q[:,1].mean()))
  dump(work/'Bcomplete_summary.json',stats)
  qafinal.image_qa(cameras,chosen,[g for g in groups if g>=221],'Bcomplete')
  # Never publish a visibly worse aggregate trial. The previous authoritative table is retained.
  total=stats['all']['holdout'][0]
  require(total['new_px']<=total['old_px']+.035,'aggregate test score degraded beyond 0.035 px')
  return stats
 finally:
  # Only the patches created inside this specific run are disposable.
  if cache.is_dir() and cache.resolve().parent==work.resolve() and work.resolve().parent==(HERE/'Bcomplete_runs').resolve():
   for p in cache.glob('[0-9][0-9][0-9]/[0-9][0-9][0-9].npz'):
    if cache.resolve() in p.resolve().parents:p.unlink()
def describe(work,state,stats):
 lines=['# 正放组增量复核', '', '当前版本使用 Bcomplete_cad.json 中的 69 个孔与毫米坐标。变换约定为 X_A = R @ X_B + t。Bcomplete_aligned.json 中的相机均已转入 A 空间。', '',
        '以 '+state['previous']+' 为前一版孔表。214–222 沿用首版最终相机，220 使用圆标修正结果。221 使用 check.55 的微调结果，222 使用 Bfull222_direct 的标记配准。', '',
        '|组别|原有照片|新标定照片|本轮采用|处置|','|---|---:|---:|---:|---|']
 for g in ('223','224','225'):
  rec=state['groups'][g];note=rec['decision']
  lines.append(f"|{g}|{rec['previous']}|{rec['calibrated']}|{state['selected'].get(g,0)}|{note}|")
 lines.extend(['','## 实测配准偏差',''])
 trans=read(work/'Bcomplete_transforms.json')
 for g in ('223','224','225'):
  d=trans.get(g,{}).get('metrics',{})
  if 'loo_mm' not in d:
   if state['selected'].get(g,0)==6:lines.append(f'- {g} 沿用最初 6 张的独立标定快照。')
   continue
  l=d['loo_mm'];m=d['marker_direct'];h=d['hole_mm']
  lines.append(f"- {g} 组。独立三维标记 {l['n']} 个，留一验证的中位和 90 分位为 {l['median']:.3f} / {l['p90']:.3f} mm。二维标记重投影为 {m['median_px']:.3f} / {m['p90_px']:.3f} px。独立匹配 {h['n']} 个孔，三维中位偏差 {h['median']:.3f} mm。")
 lines.extend(['', '## 孔边复核','', '图像坐标以 2752 × 4128 像素为准。尾号 1 用于选择，尾号 6 用于本轮前后比较。统计靠近相机一侧的预测孔边到最近图像边缘的距离，单点上限 5 px。相机标定和前次孔表可能已使用部分影像，这些数值只表示内部一致性。','','|区域|次数|更新前 px|更新后 px|','|---|---:|---:|---:|'])
 for section,label in [('all','全部孔'),('central','中心八孔')]:
  for m in stats[section]['holdout']:
   part={'total':'合计','interior':'214–220','exterior':'正放'}[m['subset']]
   lines.append(f"|{label} · {part}|{m['n']}|{m['old_px']:.3f}|{m['new_px']:.3f}|")
 lines.extend(['',f"采纳 {stats['accepted']} 孔的新参数，其余沿用旧解。最小孔心间距 {stats['min_spacing_mm']:.3f} mm。各孔的证据、未采纳候选和验证记录见同一运行目录。",'','校验图内绿线代表近侧孔口，橙线代表远侧孔口。壁厚仍按普通区域约 3.5 mm 的输入先验处理，像素误差不能作为加工精度承诺。'])
 (work/'Bcomplete_翻面配准说明.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
def replace_bytes(target,b):
 with tempfile.NamedTemporaryFile(dir=target.parent,delete=False,suffix='.part') as f:
  f.write(b);f.flush();os.fsync(f.fileno());p=Path(f.name)
 os.replace(p,target)
def publish(work,state):
 paths=sorted(work.glob('Bcomplete_*.*'))
 proof=list((work/'qaflip').glob('Bcomplete*.jpg'))
 state['files']={p.relative_to(work).as_posix():sha(p) for p in paths+proof}
 state['published']=True
 dump(work/'accepted.json',state)
 (HERE/'qaflip').mkdir(exist_ok=True)
 for p in paths+proof:
  replace_bytes(HERE/p.relative_to(work),p.read_bytes())
 # Commit manifest is written last, and references the complete immutable run directory.
 replace_bytes(HERE/'Bcomplete_ready.json',(work/'accepted.json').read_bytes())
def previous(fixed,trans):
 ready=HERE/'Bcomplete_ready.json'
 if not ready.exists():return fixed,trans,read(HERE/'Bfinal_cad.json'),'Bfinal'
 prev=read(ready);path=HERE/'Bcomplete_runs'/prev['run']
 require(path.resolve().parent==(HERE/'Bcomplete_runs').resolve(),'invalid previous run path')
 for file in ('Bcomplete_aligned.json','Bcomplete_transforms.json','Bcomplete_cad.json'):
  require(sha(path/file)==prev['files'][file],'previous run fingerprint mismatch')
 cams=read(path/'Bcomplete_aligned.json')
 expected=dict(fixed);expected.update(group_rows(read(ROOT/'aligned'/'cameras.json'),'220'))
 require(all(v==cams[k] for k,v in expected.items() if k[:3]<'223'),'frozen cameras changed in previous run')
 return cams,read(path/'Bcomplete_transforms.json'),read(path/'Bcomplete_cad.json'),prev['run']
def execute(args,work,state,baseline_fp):
 fixed,T=check_baseline()
 raw=read(args.poses)
 require(isinstance(raw,dict),'invalid pose_next snapshot')
 raw={k:v for k,v in raw.items() if re.fullmatch(r'2[12][0-9]/[0-9]{4}',k)}
 if args.self_test:
  a,b=solve_group(work,raw,'222')
  difference=np.median(np.linalg.norm((patches.X-np.array(b['t']))@np.array(b['R'])-(patches.X-np.array(T['222']['t']))@np.array(T['222']['R']),axis=1))
  require(difference<1.,'222 control set disagrees with frozen baseline')
  state.update(action='self-test',change_222_mm=float(difference),stats=b['metrics'])
  return 0
 if args.replay_test:
  state.update(action='replay-test',previous='Bfinal',selected=counts(fixed))
  selected=fixed;trans=T;oldcad=read(HERE/'Bfinal_cad.json')
 else:
  selected,trans,oldcad,state['previous']=previous(fixed,T)
  # The final image-space refinement for the 220 ring postdates the V1 vent baseline.
  solved=group_rows(read(ROOT/'aligned'/'cameras.json'),'220')
  require(len(solved)==50,'missing 220 refined ring');vec_check(solved);selected.update(solved)
  state['refined_220']=True
 upgraded=[];rejected=[]
 for g in ['223','224','225']:
  old=group_rows(selected,g);incoming=group_rows(raw,g)
  files=existing_group(g)
  info=dict(previous=len(old),calibrated=len(incoming),available=len(files),decision='沿用原解' if old else '无可用标定')
  state['groups'][g]=info
  if args.replay_test:continue
  if len(incoming)<=len(old):
   if len(files)>len(old):info['decision']='等待新一轮相机标定'
   continue
  if len(incoming)<24:
   info['decision']='标定帧不足 24 张，保留当前版本';continue
  if args.check:
   info['decision']='可尝试配准';continue
  try:
   require(set(old).issubset(incoming),'incoming calibration omits one or more accepted frame identifiers')
   require(all(k[-4:] in files for k in incoming),'JPEG or metadata still incomplete')
   rows,transform=solve_group(work,raw,g);transform['basis']=args.poses.as_posix()
   # Replace an accepted snapshot only when the full candidate has passed all checks, including the same six keys in 223.
   selected={k:v for k,v in selected.items() if not k.startswith(g+'/')}
   selected.update(rows);trans[g]=transform
   info.update(decision='整组重算通过',metrics=transform['metrics'])
   upgraded.append(g)
  except Exception as exc:
   print('REJECT',g,repr(exc));traceback.print_exc()
   info.update(decision='隔离新数据并保留原状态',reason=str(exc))
   rejected.append(g)
 state.update(selected=counts(selected),updated=upgraded,rejected=rejected)
 if args.check:
  state['action']='check';return 0
 if not upgraded and not args.replay_test:
  state['action']='rejected' if rejected else 'unchanged';return 20 if rejected else 10
 vec_check(selected)
 require(len(selected)==sum(state['selected'].values()),'duplicate camera keys')
 groups=sorted(int(g) for g in counts(selected))
 dump(work/'Bcomplete_aligned.json',selected);dump(work/'Bcomplete_transforms.json',trans)
 stats=candidate_check(work,selected,groups,oldcad,args.replay_test)
 state.update(stats=stats)
 describe(work,state,stats)
 if args.replay_test:
  require(stats['accepted']==0,'frozen replay differs from Bfinal')
  return 0
 require(frozen_files()==baseline_fp,'frozen source artifacts changed during operation')
 state['action']='published'
 publish(work,state)
 return 0
def main():
 cli=argparse.ArgumentParser(description=__doc__)
 modes=cli.add_mutually_exclusive_group()
 modes.add_argument('--check',action='store_true',help='Inspect available images and pose counts without publishing')
 modes.add_argument('--self-test',action='store_true',help='Verify independent registration of the existing 222 ring without publishing')
 modes.add_argument('--replay-test',action='store_true',help='Recompute frozen Bfinal and verify that unchanged inputs produce no accepted changes')
 cli.add_argument('--poses',type=Path,default=ROOT/'pose_next'/'cameras.json')
 args=cli.parse_args()
 folder=HERE/'Bcomplete_runs';folder.mkdir(exist_ok=True)
 run=datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_'+str(os.getpid());work=folder/run
 work.mkdir();bind(work)
 state=dict(run=run,published=False,action='starting',groups={},poses=str(args.poses.resolve()))
 rc=20
 with (work/'run.log').open('w',encoding='utf-8',buffering=1) as log,redirect_stdout(log),redirect_stderr(log):
  try:
   frozen=frozen_files();state['frozen_file_count']=len(frozen)
   rc=execute(args,work,state,frozen)
   state['frozen_unchanged']=frozen_files()==frozen
   require(state['frozen_unchanged'],'frozen outputs changed externally')
  except Exception as exc:
   rc=20;state.update(action='failed',error=str(exc));traceback.print_exc()
  state['exit_code']=rc;dump(work/'status.json',state)
 replace_bytes(HERE/'Bcomplete_status.json',(work/'status.json').read_bytes())
 print('Action',state['action'],'exit',rc,'published',state['published'])
 print('Run',work)
 for group,r in state['groups'].items():print(group,'source',r['available'],'calib',r['calibrated'],'prev',r['previous'],r['decision'],r.get('reason',''))
 if 'stats' in state:print('Stats',json.dumps(state['stats'],ensure_ascii=False))
 if 'error' in state:print('Failure',state['error'])
 return rc
if __name__=='__main__':sys.exit(main())




