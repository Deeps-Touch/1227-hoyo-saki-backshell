"""Fuse trusted A cameras, corrected 221 poses and direct marker-calibrated B groups."""
from solveB import *
def execute(extra=None,transform223=None,output='Bfinal',precomputed=False):
 current=get_calib()
 trusted={k:v for k,v in current.items() if int(k[:3])<221}
 core=home.parent/'check.55'
 corrected=json.loads((core/'aligned221.json').read_text())
 trusted.update({k:v for k,v in corrected.items() if k.startswith('221/')})
 T=json.loads((core/'221.json').read_text())
 T.update(source='check.55/221.json',basis='check.55/aligned221.json already in frame A',metrics={'median_edge_mm':.246,'median_ring_px':1.41})
 transforms={'221':T}
 for g in range(222,226):
  rows={k:v for k,v in current.items() if k.startswith(str(g)+'/')}
  if not rows:continue
  f=home/('Bfull'+str(g)+'_direct.json')
  if not f.exists():continue
  trans=json.loads(f.read_text())
  trusted.update(align_cameras(rows,trans['R'],trans['t']))
  transforms.update(controls([g]))
 if extra:
  more=json.loads(Path(extra).read_text())
  extra223={k:v for k,v in more.items() if k.startswith('223/')}
  assert extra223
  trusted.update(extra223)
  transforms['223']=json.loads(Path(transform223).read_text()) if transform223 else dict(source=str(extra),basis='A-space camera poses, no additional transform')
 groups=sorted(set(int(k[:3]) for k in trusted))
 (home/(output+'_transforms.json')).write_text(json.dumps(transforms,indent=2))
 (home/(output+'_aligned.json')).write_text(json.dumps(trusted))
 if precomputed:
  for g in groups:
   if g>=223:prepare_views(trusted,g)
  cad,rows=run(trusted,groups,output)
  summary(output);image_qa(trusted,cad,[g for g in groups if g>=221],output)
 else:exact(trusted,output,True)
if __name__=='__main__':
 cli=argparse.ArgumentParser()
 cli.add_argument('--extra',default=None)
 cli.add_argument('--transform223',default=None)
 cli.add_argument('--output',default='Bfinal')
 cli.add_argument('--precomputed',action='store_true')
 args=cli.parse_args()
 if not args.output.startswith('B') or args.output=='Bpair':raise ValueError('use only B-prefixed files')
 execute(**vars(args))
