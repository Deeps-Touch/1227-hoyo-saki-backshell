import os,cv2 as c,numpy as np,concurrent.futures as cf, shutil
from pathlib import Path
root=Path(os.getenv('RAW226'))
for sub in ['orig','med','proof']:Path(sub).mkdir(exist_ok=True)
def image(i):
 p=root/f'Z8P_{i:04}.JPG'; loc=Path('orig')/p.name
 if not loc.exists():shutil.copy2(p,loc)
 a=c.imread(str(loc),c.IMREAD_REDUCED_COLOR_4)
 c.imwrite(f'med/{i:02}.jpg',a,[1,96])
 target=np.zeros((412,304,3),np.uint8)
 h,w=a.shape[:2];s=min(380/h,300/w);a=c.resize(a,(round(s*w),round(s*h)),interpolation=c.INTER_AREA);h,w=a.shape[:2];target[32:32+h,(304-w)//2:(304-w)//2+w]=a
 c.putText(target,f'Z8P_{i:04}',(22,23),0,.7,(0,235,255),1,c.LINE_AA)
 return target
with cf.ThreadPoolExecutor(3) as pool:
 for j in range(4):
  data=list(pool.map(image,range(1+12*j,13+12*j)))
  c.imwrite(f'proof/sheet{j}.jpg',np.vstack([np.hstack(data[k:k+4]) for k in range(0,12,4)]),[1,95])
  print(j,flush=True)
