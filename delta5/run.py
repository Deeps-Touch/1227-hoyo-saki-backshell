"""Offline v2.2 build. All output remains in this directory."""
from pathlib import Path
from subprocess import run
from concurrent.futures import ThreadPoolExecutor
import os,sys,json
D=Path(__file__).resolve().parent
os.chdir(D)
os.environ['PYTHONDONTWRITEBYTECODE']='1'
def task(*names):
    for name in names:
        log=D/(name+'.log')
        with log.open('wb') as f:
            x=run([sys.executable,'-B',name+'.py'],stdout=f,stderr=f)
        print(name,x.returncode,flush=True)
        if x.returncode:
            print(log.read_text('utf8',errors='replace')[-850:],flush=True)
            raise SystemExit(x.returncode)
task('generate_delta')
with ThreadPoolExecutor(3) as pool:
    jobs=[pool.submit(task,n) for n in ('verify_delta','peak_views','bake_ao')]
    for job in jobs: job.result()
task('areas22','build_desk')
meta=json.loads((D/'mesh_checks.json').read_text())
p=D/'README.md'
text=p.read_text(encoding='utf8')
lst=text.splitlines()
for i,line in enumerate(lst):
    if line.startswith('| v22 |'):lst[i]='| v22 | v3rev/back.stl | v5-back | '+str(meta['v22']['n'])+' |'
p.write_text('\n'.join(lst)+'\n',encoding='utf8')
print('Built',meta['v22']['n'],'points',flush=True)
