"""Parametric solid generation with audited single-precision STL and unit-tagged 3MF."""
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from mating import *
import argparse,subprocess,hashlib,zipfile
def write(p,v):p.write_text(json.dumps(v,indent=2,ensure_ascii=False),encoding='utf8')
def checksum(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cutsolve(dest,name,m,ref,holes,do3mf=True):
 start=time.time();dest=Path(dest);dest.mkdir(exist_ok=True,parents=True)
 dst=dest/(name+'.stl');tmp=dest/(name+'_progress.json')
 if dst.exists() and (dest/(name+'_audit.json')).exists():
  q=json.loads((dest/(name+'_audit.json')).read_text());assert q['stl_sha256']==checksum(dst);return q
 print('Compiling',name,flush=True)
 body=m.transform(world_to_local(m))
 assert body.genus()==holes,(body.genus(),holes)
 model,checks=finish(body)
 model.units='mm';model.export(dst)
 q=tm.load_mesh(dst)
 assert q.is_volume and q.euler_number==2-2*holes
 info=dict(name=name,coordinates='latch_midpoint_mm',units='mm',exact=checks,stl_sha256=checksum(dst),extents=q.extents.tolist(),bounds=q.bounds.tolist(),volume_cm3=q.volume/1000,area_cm2=q.area/100)
 if do3mf:
  f=dst.with_suffix('.3mf');model.export(f)
  b=tm.load_mesh(f);assert b.units in ['millimeter','mm','millimeters'] and b.is_volume and np.allclose(b.extents,q.extents,atol=1.e-5) and abs(b.volume-q.volume)<.001
  assert len(b.faces)==len(q.faces) and b.euler_number==q.euler_number
  info.update(mf3_sha256=checksum(f),mf3_loaded_unit=b.units,mf3_volume_diff_mm3=float(b.volume-q.volume))
 # Export a coordinate copy for photographic reprojection. Only files in the latch datum directory go to the printer.
 d=dest/'photo_frame';d.mkdir(exist_ok=True)
 z=model.copy();z.vertices=z.vertices@M+ctr;z.export(d/dst.name)
 if name in ['back','strip','light']:
  info['locks']={}
  for h in 'AB':
   seat=inspect(q,h,d);seat['static_intersection_mm3']=collisions(q,h)
   info['locks'][h]=seat
 info['time_s']=round(time.time()-start,2)
 write(tmp,info)
 folder=dest/'check'/name;folder.parent.mkdir(exist_ok=True)
 if folder.exists():folder=folder.with_name(name+'-'+str(int(time.time())))
 with (dest/(name+'_checks.log')).open('wb') as f:
  subprocess.run([sys.executable,'-B','validation/check.py',str(dst),'--thickness','--out',str(folder)],check=True,stdout=f,stderr=subprocess.STDOUT)
 val=json.loads((folder/'summary.json').read_text())
 assert val['single_closed_oriented_shell_check'] and val['cgal_pairs']==0
 info['check']=val
 info['check_dir']=str(folder.relative_to(dest)).replace('\\','/')
 info['time_s']=round(time.time()-start,2)
 write(tmp,info);tmp.replace(dest/(name+'_audit.json'))
 print('completed',name,info['time_s'],np.round(q.extents,2),round(q.volume/1000,2),flush=True)
 return info
def generate(config,dest,names,do3mf=True):
 dest=Path(dest);dest.mkdir(exist_ok=True,parents=True)
 if (dest/'settings.json').exists():
  assert json.loads((dest/'settings.json').read_text())==config,'Select a different build directory when changing parameters.'
 write(dest/'settings.json',config)
 write(dest/'datum.json',dict(origin_mm=ctr.tolist(),world_to_print_rotation_rows=M.tolist(),A=local_pose('A').tolist(),B=local_pose('B').tolist(),note='World = print@rotation + origin_mm, row vectors. Print origin between screw pairs. +X towards A, +Y towards nameplate, +Z out of cavity.'))
 for light in [False,True]:
  cases=[n for n in names if (n=='light')==light]
  if not cases:continue
  g,th,obj=construct(config['surface_dir'],config['radial_samples'],config['max_step_mm'],config['panel_reduction_mm'] if light else 0,config=config)
  locks=fasteners(**config['fasteners'])
  for name in cases:
   blank=obj^outline_strip() if name in ['strip','mark'] else obj
   use_holes=name not in ['mark','solid']
   src=blank-locks if use_holes else blank
   nh=(4 if use_holes else 0)+(0 if name in ['strip','mark'] else len(json.load(open(config['hole_table']))))
   cutsolve(dest,name,src,config,nh,do3mf)
if __name__=='__main__':
 a=argparse.ArgumentParser()
 a.add_argument('--settings',default='settings.json');a.add_argument('--output',required=True)
 a.add_argument('--variants',nargs='+',choices=['strip','mark','back','solid','light'],default=['strip','mark','back','solid','light'])
 a.add_argument('--stl-only',action='store_true')
 args=a.parse_args()
 generate(json.load(open(args.settings,encoding='utf-8-sig')),args.output,args.variants,not args.stl_only)
