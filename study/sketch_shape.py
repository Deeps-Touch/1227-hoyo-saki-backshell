"""Use the audited print-frame STL coordinates to prepare compact vector silhouettes."""
from pathlib import Path
import os,sys
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p.parent.parent/'Tavern1227'/'libs'))
import cv2 as cv,numpy as np
cv.setNumThreads(1)
def sketch(name,angle):
    data=np.fromfile(p.parent/'candidate02'/(name+'.stl'),offset=84,dtype=[('n','3f4'),('v','9f4'),('attr','u2')])['v'].reshape((-1,3,3))
    a=np.radians(angle)
    view=np.array([[1,0],[0,-np.sin(a)],[0,-np.cos(a)]])
    x=data@view
    px=np.rint(5+(x-x.min((0,1)))*4).astype('int32')
    canvas=np.zeros(tuple((px.max((0,1))+6)[::-1]),'uint8')
    for tri in px:cv.fillConvexPoly(canvas,tri,255)
    cv.imwrite(str(p/f'{name}_mask.png'),cv.resize(canvas,(225,158)))
    c,_=cv.findContours(canvas,cv.RETR_TREE,cv.CHAIN_APPROX_SIMPLE)
    path=''
    for curve in c:
        if cv.contourArea(curve)<6:continue
        pts=cv.approxPolyDP(curve,1.8,True).reshape(-1,2)
        path+='M'+' '.join(f'{x} {y}' for x,y in pts)+'Z'
    h,w=canvas.shape
    return f'<svg viewBox="0 0 {w} {h}" class="shape" aria-hidden="true"><path fill="currentColor" fill-rule="evenodd" d="{path}"/></svg>'
for name,angle in [('mark',7),('back',-58)]:
    (p/f'shape_{name}.svg').write_text(sketch(name,angle),encoding='utf-8')

