from fit_inside import *
from surface import Skin, sph
root=Path.cwd()
sys.path.insert(0,str(root.parent/'vents'))
os.chdir(root.parent/'vents')
from combine import calibrate
cad={r['id']:r for r in json.load(open('A_cad.json'))}
data=calibrate(cad)
os.chdir(root)
skin=Skin.load('../fine/skin.npz')
to_fit={'pad_low':{},'pad_mid_control':{}}
for i,(cam,_,_) in data.items():
    C[cam.key]=(cam.K,cam.dist,cam.R,cam.t)
    a=cv.imread('../source/'+cam.key+'.jpg',0)
    contours,_=cv.findContours((a<57).astype('uint8'),cv.RETR_EXTERNAL,cv.CHAIN_APPROX_NONE)
    for c in contours:
        x,y,w,h=cv.boundingRect(c)
        if not 180<w<470 or not 100<h<285 or not 920<x<1420 or not 1100<y<2710:continue
        print('candidate',i,(x,y,w,h))
        label='pad_low' if y>{37:1850,43:2090,44:1650}[i] else 'pad_mid_control'
        for eps in (10,14,18,24,28,36,44):
            pts=cv.approxPolyDP(cv.convexHull(c),eps,True)[:,0]
            if len(pts)==4:break
        if len(pts)!=4:continue
        pts=np.roll(pts,-np.argmin(pts.sum(1)),axis=0)
        lines=[]
        for p,q in zip(pts,np.roll(pts,-1,axis=0)):
            d=q-p
            offset=c[:,0]-p;t=offset@d/(d@d)
            sel=(t>.12)&(t<.88)&(np.linalg.norm(offset-t[:,None]*d,axis=1)<14.)
            l=cv.fitLine(c[:,0][sel],cv.DIST_HUBER,0,.1,.01).ravel()
            lines.append(np.cross([l[2],l[3],1],[l[0],l[1],0]))
        v=np.cross(np.roll(lines,1,axis=0),lines)
        pts=v[:,:2]/v[:,2:]
        print(pts.round(2));to_fit[label][cam.key]=pts
print('calibration ready')
d=json.loads((D/'interior.json').read_text())
for name,u in to_fit.items():
    if len(u)<2:continue
    calc(name,u,'three 226 views with independently estimated poses using known vents, black silhouette fit','Secondary estimate. These 226 views are handheld with a narrow baseline. Use local skin for final depth.')
    temp=pieces[name]
    X=np.array(temp['corners_mm'])
    t,a,r=sph(X)
    print(name,'skin minus measured',skin.radial(t,a)-r)
    if name=='pad_mid_control':print('control delta',X-np.array(d['pad_mid']['corners_mm']))
(D/'pad_low.json').write_text(json.dumps(pieces,indent=2))
(D/'calib226.json').write_text(json.dumps({cam.key:dict(K=cam.K.tolist(),R=cam.R.tolist(),t=cam.t.tolist(),dist=cam.dist.tolist()) for cam,_,_ in data.values()},indent=2))

