"""Re-run the later capture study after append_ring.py and vents/complete.py.
Execute at project root. 'shape' and 'gs' can run independently. The print frame and
the photograph frame are both in mm and differ by a rigid transformation.
"""
import os,sys,time,json,shutil,subprocess
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
def load(f):return json.loads(Path(f).read_text(encoding='utf-8-sig'))
def dump(p,value):
 p=Path(p);p.parent.mkdir(exist_ok=True,parents=True)
 p.write_text(json.dumps(value,indent=1,ensure_ascii=False),encoding='utf-8')
def invoke(job,*a):
 print(time.strftime('%H:%M:%S'),job,flush=True);Path('log').mkdir(exist_ok=True)
 with open('log/extend_'+job+'.log','wb') as f:
  subprocess.run([sys.executable,'-B','-u',*a],stdout=f,stderr=subprocess.STDOUT,check=True)
def confirm():
 a=load('pose_new/tables/cameras.json');b=load('vents/Bcomplete_aligned.json')
 ref=load('aligned/cameras.json')
 assert set(a)==set(b)
 import numpy as np
 for k,r in b.items():
  if k[:3]<'223':
   for p in ('R','K','t','dist'):assert np.allclose(r[p],ref[k][p],rtol=1e-8,atol=1e-8),(k,p)
  else:assert np.isclose(a[k]['angle'],r['angle'])
  assert abs(np.linalg.det(r['R'])-1)<1e-6
 dump('aligned2/cameras.json',dict(sorted(b.items())))
 shutil.copytree('pose_new/tables','aligned2/tables',dirs_exist_ok=True)
 shutil.copyfile('vents/Bcomplete_transforms.json','aligned2/transforms.json')
 print('ready',len(a),'cameras')
def rings():
 a=load('aligned2/cameras.json')
 return sorted(set(k[:3] for k in a))
def shape():
 dst=Path('boundary2');dst.mkdir(exist_ok=True)
 for i in range(214,223):shutil.copyfile('boundaryFinal/'+str(i)+'.npy',dst/(str(i)+'.npy'))
 holes='vents/Bcomplete_cad.json'
 invoke('boundary','code/boundary.py','candidate04/photo_frame/back.stl','aligned2/cameras.json',str(dst),*rings()[9:])
 invoke('refit','code/refit.py',str(dst),'tips',holes,'base2')
 os.environ['HOLES']=holes
 invoke('crown1','code/crown.py','base2','boundary2','cap2','tips')
 invoke('ribs1','code/ribs.py','cap2')
 invoke('reshaped','code/fabricate.py','--settings','cap2/settings.json','--output','cap2/trial','--variants','back','--stl-only')
 invoke('retangent','code/boundary.py','cap2/trial/photo_frame/back.stl','aligned2/cameras.json','cap2/measurement','223','224','225')
 invoke('crown2','code/crown.py','cap2','cap2/measurement','cap3','cap2')
 invoke('ribs','code/ribs.py','cap3')
 shutil.copyfile('cap3/settings.json','final2.json')
 invoke('fabricate','code/fabricate.py','--settings','final2.json','--output','v2','--variants','back','solid','mark','strip','light')
 invoke('preview','code/display.py','v2','back','assembly','strip','light')
def gs():
 p=Path('aligned2');m=Path('matte2');m.mkdir(exist_ok=True)
 a=load(p/'cameras.json')
 base='v1/photo_frame/back.stl'
 os.environ['MODEL']=base
 new={k:r for k,r in a.items() if k[:3]>='223'}
 dump(p/'extra.json',new)
 for k in a:
  if k in new:continue
  src=Path('matteFinal',k+'.png');dst=m/(k+'.png')
  if not dst.exists():
   dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
 invoke('matte','code/matte.py','aligned2/extra.json',str(m))
 run='allrings'
 invoke('package','gs/pack.py','--data',run,'--groups',','.join(rings()),'--per-ring','0','--hold','3','--size','1344','--mesh',base,'--seed-count','132000','--mask',str(m),'--cameras',str(p/'cameras.json'))
 invoke('train','gs/train.py','--data',run,'--run',run,'--steps','13500','--cap','315000','--degree','2','--schedule','0:2, 2700:1','--every','4500')
def evaluate():
 run='allrings'
 invoke('assess','gs/assess.py','--run',run,'--mm')
 invoke('crop','gs/crop.py','--run',run,'--preview')
 invoke('sog','atlas/splats.py',run,'v2/splat')
 invoke('cover','atlas/covergs.py','v2',run)
def report():
 from geo import camdata
 import geo,cv2 as cv
 C=camdata('aligned2/cameras.json');geo.camdata=lambda:C
 old=cv.imwrite;cv.imwrite=lambda fn,b:cv.imencode('.jpg',b)[1].tofile('aligned2/跨高度同向对比.jpg')
 geo.contact();cv.imwrite=old
 invoke('report','code/report.py','aligned2/tables','aligned2/report')
 shutil.copyfile('aligned2/跨高度同向对比.jpg','aligned2/report/05_跨高度同向对比.jpg')
 invoke('turn','code/turnview.py','aligned2/tables','aligned2/cameras.json','aligned2/report')
def compare():invoke('compare','code/triptych.py','v2','allrings','600')
if __name__=='__main__':
 for job in sys.argv[1:]:
  assert job in ['confirm','shape','report','gs','evaluate','compare']
  globals()[job]()
  print(time.strftime('%T'),'finished',job,flush=True)

