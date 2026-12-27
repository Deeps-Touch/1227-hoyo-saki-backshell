from triangulate import *
def select(t,kind):
 used=set();sel=[]
 for i,s in enumerate(t):
  ids=[(o['key'],o['index']) for o in s['obs']]
  unique=set(ids)-used
  if len(unique)<4 or len(unique)<.5*len(ids):continue
  if s['median_px']>4 and s['high']<15:continue
  if s['qmid']<(.024 if kind=='vents' else 7) and s['high']<12:continue
  if s['baseline']<15:continue
  sel.append(i);used.update(ids)
 return sel
def sheet(t,idx,kind,out):
 l=15
 grids=np.full(((len(idx)+l-1)//l*120,l*104,3),255,np.uint8)
 shots={}
 for j,i in enumerate(idx):
  s=t[i];o=min(s['obs'],key=lambda o:o['err'])
  shots.setdefault(o['key'],[]).append((i,j,o))
 for key,rows in shots.items():
  im=cv.imread(str(home.parent/'source'/(key+'.jpg')))
  objects=json.loads((home/'obs'/(key+'.json')).read_text())[kind]
  for i,j,o in rows:
   obj=objects[o['index']];px,py=np.rint(obj['p']).astype(int)
   x=j%l*104;y=j//l*120
   radius=55 if kind=='vents' else 26
   patch=cv.getRectSubPix(im,(2*radius,)*2,(int(px),int(py)))
   grids[y:y+102,x:x+102]=cv.resize(patch,(102,102))
   cv.putText(grids,f"{i} ({t[i]['high']})",(x+2,y+116),0,.48,(30,30,30),1,cv.LINE_AA)
 cv.imwrite(str(out),grids,[1,93])
if __name__=='__main__':
 name=sys.argv[1] if len(sys.argv)>1 else 'A'
 for kind in ['vents','rings']:
  t=json.loads(Path(name+'_tracks.json').read_text())[kind]
  idx=select(t,kind)
  print(kind,len(idx),idx)
  sheet(t,idx,kind,name+'_'+kind+'_crop.jpg')
