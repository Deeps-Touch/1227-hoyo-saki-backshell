from fusefinal import *
from qafinal import table,summary,image_qa
def stage(groups,old=None,use='to_A'):
 cams=get_calib() if old is None else json.load(open(home/old))
 transforms={}
 for g in groups:
  if g<218:continue
  if g==221:
   cams.update(json.load(open(home.parent/'trial221'/'aligned.json')))
   T=json.load(open(home/'Bfixed221_direct.json'))
   transforms[g]=dict(R=T['R'],t=T['t'],method='trial221',basis='trial221/cameras.json')
   continue
  fname=('Bfull' if g>221 else 'B')+str(g)+'_'+(use if g>221 else 'to_A')+'.json'
  T=json.loads((home/fname).read_text())
  rows={k:v for k,v in cams.items() if k.startswith(str(g)+'/')}
  cams.update(align_cameras(rows,T['R'],T['t']))
  transforms[g]=dict(R=T['R'],t=T['t'],method=fname,basis='pose_next/cameras.json')
 return cams,transforms
def process(groups,name,prep=None,ids=None):
 cams,t=stage(groups)
 if prep:
  for g in prep:prepare_views(cams,g)
 (home/(name+'_aligned.json')).write_text(json.dumps(cams))
 (home/(name+'_transforms.json')).write_text(json.dumps(t,indent=2))
 cad,rows=run(cams,groups,name,ids)
 if not ids:
  summary(name)
  image_qa(cams,cad,[g for g in groups if g>=221],name)
if __name__=='__main__':
 groups=list(range(214,int(sys.argv[1])+1));name=sys.argv[2]
 process(groups,name,[int(i) for i in sys.argv[3:]])
