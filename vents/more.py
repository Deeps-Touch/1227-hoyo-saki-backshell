from pathlib import Path
import numpy as np,cv2 as cv,sys,os
from PIL import Image
r=Path(sys.argv[1]);cv.setNumThreads(1)
for g,j in [(214,1),(214,15),(215,7),(216,1),(217,24),(218,1)]:
 f=next(r.glob(str(g)+'*'))/('Z8P_%04d.JPG'%j)
 p=Path('images');p.mkdir(exist_ok=True)
 fp=p/('%d_%04d.jpg'%(g,j))
 u=Path(__file__).resolve().parents[1]/'source'/str(g)/('%04d.jpg'%j)
 if not fp.exists():
  if u.exists():a=cv.imread(str(u))
  else:a=cv.imdecode(np.fromfile(str(f),np.uint8),cv.IMREAD_REDUCED_COLOR_2)
  cv.imwrite(str(fp),a,[1,96])
 a=cv.imread(str(fp));print(g,j,a.shape)
 cv.imwrite('s%d_%04d.jpg'%(g,j),cv.resize(a[650:3300,300:2400],(597,750)))
 if g==214 and j==1:cv.imwrite('marks.png',a[1880:2550,680:1670])
