from fusion import *
def merged(groups,fpath=None):
 if fpath is None:cams=get_calib()
 else:cams=json.load(open(fpath))
 for g in groups:
  if g<218:continue
  if g==221:
   cams.update(json.load(open(home/'B221_aligned28.json')))
   continue
  transform=read_transform(g)
  rows={k:v for k,v in cams.items() if k.startswith(str(g)+'/')}
  cams.update(align_cameras(rows,transform['R'],transform['t']))
 return cams
if __name__=='__main__':
 groups=list(range(214,223))
 cams=merged(groups,home/'B_stage28_poses.json')
 run(cams,groups,'Btest',[64,65,66,67,68,69,70,71,52,53,59,61,63])
