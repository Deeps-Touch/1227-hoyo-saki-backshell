from pathlib import Path
import cv2 as c,numpy as np,sys
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
def one(p):
 im=Image.open(p)
 if p.name.lower()=='z8p_0001.jpg':
  ex=im.getexif();print(p.parent.name,im.size,ex.get(274),ex.get(306),str(ex.get_ifd(34665).get(37386)))
 x=c.imdecode(np.fromfile(str(p),np.uint8),c.IMREAD_REDUCED_COLOR_8)
 if x is None:return
 c.imwrite('qc/'+p.parent.name[:3]+'_'+p.stem+'.jpg',x)
paths=[]
for d in sorted(Path(sys.argv[1]).iterdir()):
 if not d.is_dir():continue
 a=sorted(d.glob('Z8P_*.JPG'))
 a=[p for p in a if '(' not in p.name and '（' not in p.name]
 if a:paths.extend(a[::12])
with ThreadPoolExecutor(4) as pool:list(pool.map(one,paths))
