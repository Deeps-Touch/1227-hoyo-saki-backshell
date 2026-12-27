"""Hand-traced approximation from 226 / Z8P_0031. Not an exact-original font.
The fitted frame spans [0,50] x [0,22] in provisional mm, x right, y down.
Pass a measured width and height if the registered surface indicates otherwise.
Python + numpy + shapely 2 + OpenCV. No fonts, external calls or user paths."""
from pathlib import Path
import numpy as np
import cv2 as cv
from shapely import Polygon, LineString, box, union_all, to_geojson, affinity
from shapely.geometry.polygon import orient
import json

def bez(a,b,c,d,n=27):
    t=np.linspace(0,1,n+1)[:,None]
    return (1-t)**3*a+3*t*(1-t)**2*b+3*(1-t)*t**2*c+t**3*d
def line(w,*points):
    return LineString(points).buffer(w/2,cap_style='flat',join_style='mitre',mitre_limit=2)
def curve(w,*groups):
    return line(w,*np.vstack([bez(*groups[i:i+4]) for i in range(0,len(groups)-1,3)]))
def shapes():
    kaku=union_all([box(0,0,1000,440).difference(box(9,9,991,431)),box(0,217,1000,224)])
    ko=line(15,(33,88),(79,88),(79,150),(33,150))
    u=union_all([line(14,(145,73),(145,96)),line(15,(113,118),(113,94),(144,94)),curve(16,(143,94),(162,94),(176,92),(174,104),(174,133),(157,148),(140,158))])
    yo=union_all([line(15,(222,86),(264,86),(264,151),(222,151)),line(14,(225,118),(264,118))])
    kou=union_all([box(403,69,478,84),box(436,78,452,155),box(397,145,484,160)])
    # 戶 and 方 share the same narrow baseline in the reference.
    fusa=union_all([box(547,60,561,74),line(12,(502,169),(508,135),(508,73),(577,73),(577,98),(508,98)),
        line(12,(544,100),(546,119)),box(516,114,586,126),
        curve(13,(546,124),(543,141),(537,152),(520,165)),
        line(12,(540,137),(572,137),(569,166),(553,166))])
    kawa=union_all([line(19,(630,40),(651,54)),line(19,(626,87),(647,98)),line(22,(647,125),(626,173)),
        box(664,34,754,53),line(19,(728,44),(728,174),(700,174)),
        box(661,72,709,135).difference(box(675,87,695,120))])
    you=union_all([line(16,(827,33),(809,121),(841,167)),
        line(17,(805,73),(851,73),(840,119),(822,151),(801,172)),
        line(18,(864,58),(928,40)),line(18,(894,50),(894,102)),box(855,95,939,113),
        curve(20,(895,104),(893,129),(886,154),(864,175)),
        curve(20,(896,105),(902,128),(916,158),(938,174))])
    upper=[ko,u,yo,affinity.translate(u,192,-1),kou,fusa,kawa,you]
    C=curve(22,(105,278),(90,261),(68,264),(56,280),(39,302),(40,347),(53,370),(65,390),(90,393),(108,373))
    U=curve(23,(146,262),(146,285),(145,318),(147,347),(148,399),(207,400),(209,347),(210,318),(210,285),(210,262))
    S=curve(22,(316,281),(296,259),(260,266),(260,295),(260,311),(273,320),(291,328),(308,335),(320,342),(318,361),(316,392),(275,394),(254,373))
    T=union_all([box(348,262,421,283),box(373,279,396,389)])
    O=curve(22,(490,273),(538,273),(536,379),(490,379),(445,379),(443,273),(490,273))
    M=Polygon([(566,389),(566,262),(593,262),(616,324),(640,262),(668,262),(668,389),(647,389),(647,332),(649,304),(645,315),(623,368),(610,368),(587,313),(584,304),(586,332),(586,389)])
    I=box(705,262,729,389)
    Z=Polygon([(763,262),(829,262),(829,279),(786,368),(830,368),(830,389),(757,389),(757,371),(801,283),(763,283)])
    E=union_all([box(862,262,886,389),box(880,262,927,283),box(880,314,923,335),box(880,368,931,389)])
    lower=[C,U,S,T,O,M,I,Z,E]
    return kaku,union_all(upper),union_all(lower)

def outline(w=50,h=22,frame=True):
    a,b,c=shapes()
    p=union_all([a,b,c] if frame else [b,c]).buffer(-.6).buffer(.6).simplify(.13)
    assert p.is_valid,"Invalid tracing"
    return affinity.scale(p,w/1000,h/440,origin=(0,0))
def save(out):
    out=Path(out)
    out.mkdir(exist_ok=True,parents=True)
    check=[]
    for name,frame in [('relief',True),('letters',False)]:
        p=outline(frame=frame)
        paths=[]
        mask=np.zeros((880,2000),'uint8')
        polygons=sorted(p.geoms,key=lambda poly:-poly.area)
        for poly in polygons:
            poly=orient(poly)
            for i,ring in enumerate([poly.exterior,*poly.interiors]):
                coords=np.array(ring.coords)
                cv.fillPoly(mask,[np.rint(coords*40).astype('int32')],0 if i else 255)
                paths.append('M'+' L'.join('%.4f %.4f'%(x,y) for x,y in coords[:-1])+' Z')
        cv.imwrite(str(out/(name+'_mask.png')),mask)
        (out/(name+'.svg')).write_text('<svg xmlns="http://www.w3.org/2000/svg" width="50mm" height="22mm" viewBox="0 0 50 22"><title>226 / 0031 — fitted relief, nominal width 50 mm</title><path fill="black" fill-rule="evenodd" d="'+' '.join(paths)+'"/></svg>\n',encoding='utf8')
        (out/(name+'.geojson')).write_text(to_geojson(p),encoding='utf8')
        check.append(dict(layer=name,valid=bool(p.is_valid),regions=len(polygons),bounds=p.bounds,area_mm2=p.area))
    (out/'checks.json').write_text(json.dumps(check,indent=2),encoding='utf8')
    print(check)
    preview=cv.imread(str(out/'relief_mask.png'),0)
    ref=out.parent/'proof'/'relief31.jpg'
    if ref.exists():
        a=cv.imread(str(ref))
        b=(255.-preview[:,:,None].astype(float)/255.*np.array([215,210,205])).astype('uint8')
        cv.imwrite(str(out/'trace_check.jpg'),cv.resize(np.vstack((a,b)),(1100,968),interpolation=cv.INTER_AREA),[1,98])
if __name__=='__main__':
    save(Path(__file__).resolve().parent/'badge')


