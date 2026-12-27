from hardware import *
import cv2 as cv
from math import sin,cos,radians
folder=BASE/'hardware'
def set_view(direction,roll):
    n=np.array(direction)/np.linalg.norm(direction)
    r=np.cross([0,1,0],n);r/=np.linalg.norm(r)
    d=np.cross(n,r)
    return np.array([r*cos(roll)+d*sin(roll),-r*sin(roll)+d*cos(roll),n]).T
def view(parts,az,el,size=670,scale=17.,roll=0.,center=[0,4.3,2.]):
    M=set_view([sin(radians(az))*cos(radians(el)),sin(radians(el)),cos(radians(az))*cos(radians(el))],radians(roll))
    canvas=np.zeros((size,size,3),np.uint8)
    depth=np.full((size,size),-1e5)
    for mesh in parts.values():
        points=((mesh.vertices-center)@M)*scale+[size/2,size/2,0]
        tris=points[mesh.faces]
        n=mesh.face_normals@M
        light=np.array([-.4,-.64,.655]);light/=np.linalg.norm(light)
        shade=0.53+np.maximum(0.,n@light)*.44+.33*np.maximum(0.,n@[-.2,-.36,.92])**15
        shade+=.25*np.maximum(0.,n@[.6,.2,.78])**9
        colors=np.minimum(255,shade[:,None]*np.array(mesh.metadata['rgba'][:3][::-1])).astype(np.uint8)
        for t,normal,col in zip(tris,n,colors):
            if normal[2]<=0: continue
            x0,y0=t[:,:2].min(0).astype(int).clip(0,size-1)
            x1,y1=np.ceil(t[:,:2].max(0)).astype(int).clip(0,size-1)
            if x1<=x0 or y1<=y0:continue
            o=t[0];a,b=t[1:]-o
            det=a[0]*b[1]-b[0]*a[1]
            if abs(det)<1e-10:continue
            x=np.arange(x0,x1+1)[None,:]-o[0]
            y=np.arange(y0,y1+1)[:,None]-o[1]
            u=(b[1]*x-b[0]*y)/det
            v=(a[0]*y-a[1]*x)/det
            sl=np.s_[y0:y1+1,x0:x1+1]
            z=u*a[2]+v*b[2]+o[2]
            sel=(u>=-1e-7)&(v>=-1e-7)&(u+v<=1.0000001)&(z>depth[sl])
            depth[sl][sel]=z[sel]
            canvas[sl][sel]=col
    canvas[depth==-1e5]=[43,36,30]
    return canvas
if __name__=='__main__':
    parts=build()
    ls=[]
    for az,el in [(0,0),(28,-28),(-76,-18),(150,-24)]:
        a=view(parts,az,el,1000,26.)
        ls.append(cv.resize(a,(500,500),interpolation=cv.INTER_AREA))
    cv.imwrite(str(folder/'four_views.jpg'),np.vstack([np.hstack(ls[:2]),np.hstack(ls[2:])]),[1,98])
