from pathlib import Path
import cv2 as cv,numpy as np,os,sys,json,re,csv,time,concurrent.futures as cf
from PIL import Image
from io import BytesIO
cv.setNumThreads(1)
root=Path(sys.argv[1]);base=Path('source');log=Path('log')
def sample(path):
 g=path.parent.name[:3];key=path.stem[-4:];dest=base/g
 dest.mkdir(exist_ok=True)
 filename=dest/(key+'.jpg')
 stats=dest/(key+'.json')
 if stats.exists() and filename.exists():return True
 try:
  buf=path.read_bytes()
  if not buf.endswith(b'\xff\xd9'):raise ValueError('jpeg not closed')
  im=Image.open(BytesIO(buf));a=im.getexif();b=a.get_ifd(34665)
  frame=cv.imdecode(np.frombuffer(buf,np.uint8),cv.IMREAD_REDUCED_COLOR_2)
  if frame is None:raise ValueError('bad JPEG')
  y=cv.cvtColor(frame,cv.COLOR_BGR2GRAY);H,W=y.shape
  info=dict(group=g,num=key,src=path.name,bytes=len(buf),shape=[W,H],orientation=a.get(274),time=a.get(306),iso=b.get(34855),aperture=float(b.get(33437,0)),speed=float(b.get(33434,0)),lens=float(b.get(37386,0)),tags={})
  roi=cv.resize(y[H//3:2*H//3,W//4:3*W//4],(720,720),interpolation=cv.INTER_AREA)
  info.update(mean=round(float(roi.mean()),2),sharp=round(float(cv.Laplacian(roi,cv.CV_32F).std()),2))
  if g!='226':
   for method in [0,1]:
    d=cv.aruco.DetectorParameters();d.cornerRefinementMethod=cv.aruco.CORNER_REFINE_SUBPIX;d.minMarkerPerimeterRate=.045
    d.adaptiveThreshWinSizeStep=8
    if method==1:d.useAruco3Detection=False;d.cornerRefinementMethod=cv.aruco.CORNER_REFINE_APRILTAG;d.aprilTagQuadDecimate=1.5
    det=cv.aruco.ArucoDetector(cv.aruco.getPredefinedDictionary(cv.aruco.DICT_APRILTAG_36h11),d)
    cr,ids,_=det.detectMarkers(y)
    if ids is not None:
     for corners,k in zip(cr,ids.flatten()):
      if not (90<=k<=155):continue
      c=corners.reshape(4,2).copy()
      if c.min()<12 or c[:,0].max()>W-12 or c[:,1].max()>H-12:continue
      cv.cornerSubPix(y,c,(5,5),(-1,-1),(3,30,.01))
      if str(k) not in info['tags']:info['tags'][str(k)]=c.round(3).tolist()
    if len(info['tags'])>=6:break
  assert cv.imwrite(str(filename.with_suffix('.tmp.jpg')),frame,[1,97]);os.replace(filename.with_suffix('.tmp.jpg'),filename)
  stats.with_suffix('.tmp').write_text(json.dumps(info));os.replace(stats.with_suffix('.tmp'),stats)
  print(g,key,len(info['tags']),flush=True);return True
 except Exception as e:print(g,key,repr(e),flush=True);return False
def survey():
 groups={};raws={};skipped=[];sizes=0;allfiles=[]
 for folder in sorted(root.iterdir()):
  if not folder.is_dir() or not folder.name[:3].isdigit():continue
  g=folder.name[:3];rows={};groups[g]=rows
  for f in sorted(folder.iterdir()):
   if not f.is_file():continue
   ext=f.suffix.upper()
   if re.search(r'[\(（]\d+[\)）]$',f.stem):skipped.append(f.name);continue
   v=f.stat();sizes+=v.st_size;allfiles.append([folder.name,f.name,v.st_size,int(v.st_mtime)])
   if ext not in ['.JPG','.NEF']:continue
   if re.match('^Z8P_[0-9]{4}$',f.stem,re.I) and v.st_size>500000:
    rows.setdefault(f.stem[-4:],{})[ext]=f
 summary={k:dict(jpg=sum('.JPG' in x for x in v.values()),nef=sum('.NEF' in x for x in v.values()),pairs=sum(len(x)==2 for x in v.values()),missing=[n for n,x in v.items() if len(x)!=2],unseen=[f'{n:04d}' for n in range(1,max([int(j) for j in v] or [0])+1) if f'{n:04d}' not in v]) for k,v in groups.items()}
 info=dict(timestamp=time.strftime('%F %T'),groups=summary,excluding_duplicates=len(allfiles),bytes=sizes,ignored=len(skipped))
 (log/'inventory.tmp').write_text(json.dumps(info,indent=2));os.replace(log/'inventory.tmp',log/'inventory.json')
 with open(log/'source.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['folder','file','bytes','mtime']);w.writerows(allfiles)
 return groups,info
if __name__=='__main__':
 last='';steady=0
 while True:
  try:
   groups,info=survey()
   jobs=[v['.JPG'] for g,rows in groups.items() for n,v in sorted(rows.items()) if '.JPG' in v and not (base/g/(n+'.json')).exists()]
   with cf.ThreadPoolExecutor(5) as pool:
    list(pool.map(sample,jobs))
   if last==info['bytes']:steady+=1
   else:steady=0
   last=info['bytes']
   if steady>1 and len(groups)==13 and info['excluding_duplicates']>=1320 and all(not v['missing'] and not v['unseen'] and v['pairs']>=45 for v in info['groups'].values()) and len(jobs)==0:
    print('complete',flush=True);break
  except Exception as e:print(repr(e),flush=True)
  time.sleep(30)
