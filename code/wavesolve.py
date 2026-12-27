"""Re-fit all full circles and one sufficiently observed incoming ring. Keep previous solve intact on failure."""
from pathlib import Path
import os,json,sys,time,subprocess as sp,shutil
os.environ['OPENBLAS_NUM_THREADS']='1'
def step():
 groups=[];counts=[];skipped=[]
 for g in map(str,range(214,226)):
  files=list(Path('source',g).glob('*.json'))
  if len(files)<24:continue
  tagsets=[set(json.loads(f.read_text())['tags']) for f in files]
  if sum(len(x)>=2 for x in tagsets)<3:
   skipped.append(g);continue
  groups.append(g);counts.append(len(files))
 p=Path('pose_next');dest=Path('minibundle');out=Path('log/online.log')
 prev=json.load(open(p/'cameras.json'))
 if not counts or sum(counts)==len(prev) or counts[-1] not in range(24,50) and counts[-1]!=50:return
 if counts[-1]<50 and sum(k[:3]==groups[-1] for k in prev)>=24:return
 def run(a,f):sp.run([sys.executable,'-B','-u']+a,check=True,stdout=f,stderr=sp.STDOUT)
 print(time.strftime('%T'),groups,counts,'excluded',skipped,flush=True)
 os.environ['POSE_DIR']=str(dest)
 with out.open('wb') as f:
  run(['vents/batch.py'],f)
  run(['code/fit.py',*groups],f)
  fit=json.load(open(dest/'fit.json'))
  if max(r['median_px'] for r in fit['groups'])>2.1:
   print('high residual',flush=True);return
  for k in ['fit.json','frames.csv','tag_xyz.json','cameras.json']:
   shutil.copyfile(dest/k,p/(k+'.tmp'));os.replace(p/(k+'.tmp'),p/k)
  run(['code/recover.py','pose_next','pose_refine','220'],f)
 print(time.strftime('%T'),'done',sum(counts),flush=True)
if __name__=='__main__':
 for k in range(106 if '--watch' in sys.argv else 1):
  try:step()
  except Exception as x:print(time.strftime('%T'),repr(x),flush=True)
  if len(json.load(open('pose_next/cameras.json')))==600 or '--watch' not in sys.argv:break
  time.sleep(15)
