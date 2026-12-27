"""Final fusion from the parent project's A-space cameras. Requires final alignment output and only writes under vents/."""
from fusefinal import *
from qafinal import summary,image_qa
import argparse, shutil
def exact(cameras,output,partial=False):
 groups=sorted(set(int(k[:3]) for k in cameras if 214<=int(k[:3])<=225))
 if not partial:
  assert groups==list(range(214,226))
  for g in groups:
   count=sum(k.startswith(str(g)+'/') for k in cameras)
   assert count>=40,(g,count)
 for g in groups:prepare_views(cameras,g)
 (home/(output+'_aligned.json')).write_text(json.dumps(cameras))
 cad,rows=run(cameras,groups,output)
 summary(output)
 image_qa(cameras,cad,[g for g in groups if g>=221],output)
 return cad,rows
def controls(groups):
 transforms={}
 for g in groups:
  if int(g)<=221:continue
  path=home/('Bfull'+str(g)+'_direct.json')
  pose=json.loads(path.read_text());metrics=json.loads((home/('Bfull'+str(g)+'_metrics.json')).read_text())
  transforms[str(g)]=dict(R=pose['R'],t=pose['t'],method=path.name,basis='pose_next/cameras.json',metrics=metrics)
 return transforms
def defaults(c221):
 cams=get_calib();groups=sorted(set(int(k[:3]) for k in cams if 214<=int(k[:3])<=225))
 corrected221=json.load(open(c221))
 cams.update({k:v for k,v in corrected221.items() if k.startswith('221/')})
 for g in groups:
  if g<222:continue
  transform=json.loads((home/('Bfull'+str(g)+'_direct.json')).read_text())
  rows={k:v for k,v in cams.items() if k.startswith(str(g)+'/')}
  cams.update(align_cameras(rows,transform['R'],transform['t']))
 return cams
if __name__=='__main__':
 cli=argparse.ArgumentParser()
 cli.add_argument('--cameras',default=None)
 cli.add_argument('--corrected221',default=str(home.parent/'trial221'/'aligned.json'))
 cli.add_argument('--output',default='Bfinal')
 cli.add_argument('--partial',action='store_true')
 args=cli.parse_args()
 output=args.output
 if not output.startswith('B') or output in ('Bpair',):raise ValueError('use new B-prefixed file name')
 cameras=json.load(open(args.cameras)) if args.cameras else defaults(args.corrected221)
 groups=sorted(set(int(k[:3]) for k in cameras if 214<=int(k[:3])<=225))
 (home/(output+'_transforms.json')).write_text(json.dumps(controls(groups),indent=2))
 exact(cameras,output,args.partial)
