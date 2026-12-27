from pathlib import Path
import numpy as np,cv2,sys,os
from PIL import Image
r=Path(sys.argv[1]);cv2.setNumThreads(1)
for g in [214,215,216,217,218]:
 f=next(r.glob(str(g)+'*'))/'Z8P_0001.JPG'; head=open(f,'rb').read(200000)
 im=Image.open(f);print(g,im.size,im.getexif().get(274))
 start=head.find(b'\xff\xd8',2);end=head.find(b'\xff\xd9',start)
 print(start,end)
 if start>0 and end>=0:
  a=cv2.imdecode(np.frombuffer(head[start:end+2],np.uint8),1)
  if a is not None: print(a.shape);cv2.imwrite('preview%d.jpg'%g,a)
 if g==214:
  a=cv2.imdecode(np.fromfile(str(f),np.uint8),cv2.IMREAD_REDUCED_COLOR_4);print(a.shape);cv2.imwrite('214.jpg',a)
