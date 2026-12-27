from interior import *
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares
from functools import lru_cache
pieces={}
def calc(key,uv,fit='ordered',explain=''):
    X,errors=tri(uv)
    points=X[:4]
    widths=[np.linalg.norm(points[0]-points[1]),np.linalg.norm(points[3]-points[2])]
    heights=[np.linalg.norm(points[0]-points[3]),np.linalg.norm(points[1]-points[2])]
    dx=(points[1]+points[2]-points[0]-points[3])*.5
    dy=(points[2]+points[3]-points[1]-points[0])*.5
    x=dx/np.linalg.norm(dx)
    y=dy-x*(dy@x)
    y/=np.linalg.norm(y)
    z=np.cross(x,y)
    origin=points.mean(0)
    axes=np.stack([x,y,z],axis=1)
    print(key, 'mean4',origin.round(2), 'width height',np.round([widths,heights],2),'errors',np.median(errors,axis=0).round(2))
    print('xyz',X.round(2))
    print('local',((X-origin)@axes).round(2))
    pieces[key]=dict(corners_mm=points.round(4).tolist(),mean_of_corners_mm=origin.round(4).tolist(),dimensions_mm=[round(np.mean(widths),3),round(np.mean(heights),3)],axes_as_columns=axes.round(7).tolist(),other_points=X[4:].round(4).tolist(),other_points_local=((X[4:]-origin)@axes).round(4).tolist(),median_px=np.median(errors,axis=0).round(3).tolist(),nviews=len(uv),img_uv={n:i.round(2).tolist() for n,i in uv.items()},method=fit,description=explain)
def meta(label):
    return json.loads((D/(label+'.json')).read_text())
def fromgrid(label,g):
    m=meta(label)
    w,h=m['sz']
    flip=m['flip']
    uv={}
    for i,pts in enumerate(g):
        if pts is None:continue
        name,center=m['meta'][i]
        a=np.array(pts).reshape(-1,2)-[w*(i%4),h*(i//4)]
        if flip:a=[w-1,h-1]-a
        uv[name]=a+center-[w//2,h//2]
    return uv
def masks(label):
    m=meta(label)
    w,h=m['sz']; image=cv.imread(str(D/(label+'.jpg')),0)
    uvs={}
    for i,(n,xy) in enumerate(m['meta']):
        if label=='mid' and i%4 not in [1,2]:continue
        a=image[(i//4)*h:(i//4+1)*h,(i%4)*w:(i%4+1)*w]
        mask=(a<57).astype('uint8');mask[:23]=0
        cs,_=cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_NONE)
        c=max(cs,key=cv.contourArea)
        v=cv.convexHull(c).reshape(-1,2)
        for eps in range(2,38):
            pts=cv.approxPolyDP(v,eps,True)[:,0]
            if len(pts)==4:break
        k=np.argmin(pts[:,1]) if label.startswith('side') else np.argmin(pts.sum(1))
        pts=np.roll(pts,-k,axis=0)
        if label=='sideB':pts=np.roll(pts,1,axis=0)
        # refit four straight boundaries to the detected silhouette (excludes corners and stray fibres)
        lines=[]
        for p,q in zip(pts,np.roll(pts,-1,axis=0)):
            d=q-p
            a=c[:,0]-p
            t=a@d/(d@d)
            sel=(t>.12)&(t<.88)&(np.linalg.norm(a-t[:,None]*d,axis=1)<9.)
            sub=c[:,0][sel]
            l=cv.fitLine(sub,cv.DIST_HUBER,0,.1,.01).ravel()
            lines.append(np.cross([l[2],l[3],1],[l[0],l[1],0]))
        v=np.cross(np.roll(lines,1,axis=0),lines)
        pts=v[:,:2]/v[:,2:]
        uvs[n]=pts+xy-[w//2,h//2]
    return uvs
if __name__=='__main__':
    g=[
[91,100,329,45,343,150,104,204,210,68,224,169,209,148],
[521,83,769,61,777,167,527,188,645,69,651,174,645,150],
[956,66,1204,79,1204,184,955,172,1081,69,1080,174,1078,148],
[1392,56,1634,88,1632,193,1387,162,1512,68,1511,172,1509,147],
[118,343,307,314,316,403,126,432,213,322,221,411,213,391],
[548,334,744,322,749,411,552,422,646,323,651,411,644,390],
[982,324,1177,331,1176,422,981,413,1079,323,1077,411,1075,391],
[1424,315,1608,343,1603,431,1419,405,1517,324,1512,412,1511,393],
[111,587,312,558,324,655,122,681,210,564,224,658,214,634],
[540,583,747,561,756,657,550,678,643,563,653,657,646,634],
[975,574,1182,570,1186,667,978,669,1078,566,1082,658,1078,636],
[1416,568,1614,576,1612,673,1415,665,1514,566,1512,659,1513,635]]
    calc('nameplate',fromgrid('logo',g),'manual corners and on-surface centroids','Readable orientation from inside. TL TR BR BL then approximated top centre, bottom centre, centre of letter O.')
    g2=[
[72,87,336,20,400,152,40,235],
[496,67,800,39,846,185,456,221],
[925,44,1244,59,1270,212,892,197],
[1358,31,1666,72,1698,226,1326,185],
[99,327,331,292,366,423,62,466],
[523,315,771,301,800,432,493,454],
[952,303,1202,313,1234,446,924,438],
[1398,293,1631,329,1660,456,1367,429],
[90,569,340,534,377,679,60,718],
[508,563,778,540,809,682,477,714],
[943,553,1215,549,1245,697,917,703],
[1387,546,1640,557,1670,706,1357,699]]
    calc('nameplate_field',fromgrid('logo',g2),'manual extrapolation of rounded corners','Approximate outer field only. Corners are rounded, not hard vertices.')
    sq=[
[70,42,211,27,230,183,66,210,176,84,111,156],
[331,36,502,31,505,195,332,200,456,90,383,152],
[614,22,791,35,779,206,604,190,734,95,655,146],
[909,17,1074,51,1042,215,878,178,1009,100,928,140],
None,[346,286,486,286,483,425,347,424,449,331,389,380],
[630,280,773,286,763,426,621,416,726,333,664,381],None,
[68,536,199,513,208,648,76,668,171,567,117,626],
[346,527,491,519,484,660,348,665,450,571,388,624],
[629,516,775,528,763,668,620,653,726,576,660,620],
[915,509,1055,545,1027,673,890,646,1003,579,936,613]]
    calc('square_field',fromgrid('square',sq),'manual extrapolation of outer rounded corners','Seen from inside tongue uppermost. Last two points are centres of paper targets on the top face.')
    for n in ['top','sideA','sideB','mid']:
        calc('pad_'+n,masks(n),'segmentation of black region, fit four contours','The measured surface is the visible fibre layer, not the attachment face.')
    (D/'interior.json').write_text(json.dumps(pieces,indent=2))
