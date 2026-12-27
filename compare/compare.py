"""Calibrated re-projection QC for photo_frame/back.stl. No network or writes outside the chosen report folder.
The matching stage operates on the camera JPEGs. It never loads a training silhouette or a fitted contour."""
from pathlib import Path
import argparse,csv,hashlib,os,json,sys,time
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
os.environ.setdefault("OPENBLAS_NUM_THREADS","1")
for p in [ROOT/'libs',ROOT/'validation/libs']:
    if p.is_dir():sys.path.insert(0,str(p))
import numpy as np,cv2 as cv
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
from PIL import Image,ImageFont,ImageDraw
from scipy.ndimage import gaussian_filter1d
cv.setNumThreads(2)
F=np.float32
def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def mm(a):return np.asarray(a,dtype=np.float64)
def names(n):return n.replace('/','_')
def image(src,n):
    im=cv.imdecode(np.fromfile(src/(n+'.jpg'),dtype=np.uint8),cv.IMREAD_COLOR|cv.IMREAD_IGNORE_ORIENTATION)
    if im is None:raise IOError(n)
    return im
class Camera:
    def __init__(self,details):
        self.K,self.d,self.R,self.t=[mm(details[k]) for k in ['K','dist','R','t']]
        self.t=self.t.reshape(3)
        self.C=-self.t@self.R
    def project(self,X):
        p=np.ascontiguousarray(X,dtype=np.float64).reshape(-1,3)
        return cv.projectPoints(p,self.R,self.t,self.K,self.d)[0].reshape(-1,2)
    def rays(self,P):
        xy=cv.undistortPoints(np.asarray(P,dtype='f').reshape(-1,1,2),self.K,self.d).reshape(-1,2)
        return np.column_stack([xy,np.ones(len(xy),F)])@self.R.astype(F)
    def depth(self,X):return mm(X)@self.R[2]+self.t[2]
    def per_pixel(self,z):return np.asarray(z)/self.K[0,0]
class Shell:
    def __init__(self,file):
        with Path(file).open('rb') as handle:n=int.from_bytes(handle.read(84)[80:84],'little')
        if n*50+84!=Path(file).stat().st_size:raise ValueError('Requires binary STL, in photo coordinates')
        x=np.fromfile(file,dtype=[('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')],count=n,offset=84)
        self.v=np.ascontiguousarray(x['v'].reshape(-1,3),dtype=F)
        if abs((self.v[:,2].min()+self.v[:,2].max())*.5-190)>70:raise ValueError('Use the photo_frame version, not the print frame')
        self.f=np.arange(len(self.v),dtype=np.int32).reshape(-1,3)
        self.scene=EmbreeScene()
        self.mesh=TriangleMesh(self.scene,self.v,self.f)
    def cast(self,start,ray):
        n=max(len(start.reshape(-1,3)),len(ray.reshape(-1,3)))
        p=np.array(np.broadcast_to(start,(n,3)),'f',order='C',copy=True)
        q=np.array(np.broadcast_to(ray,(n,3)),'f',order='C',copy=True)
        r=self.scene.run(p,q,output=True)
        return np.where(r['primID']>=0,r['tfar'],np.inf)
    def depth(self,c,px):
        return self.cast(c.C,c.rays(px))
    def scan(self,origin,orient,x,y,start_z,direction=1):
        U,V=np.meshgrid(x,y)
        p=mm(origin)+np.column_stack((U.ravel(),V.ravel(),np.full(U.size,start_z)))@orient.T
        z=self.cast(p,orient[:,2]*direction)
        return (start_z+direction*z).reshape(U.shape)
    def roimask(self,c,shape):
        uv=c.project(self.v[::23])
        x,y=np.maximum(0,np.floor(uv.min(0)).astype(int)-48)
        right,bottom=np.minimum(shape[1::-1],np.ceil(uv.max(0)).astype(int)+49)
        W,H=right-x,bottom-y
        rows=[]
        for y0 in range(y,bottom,96):
            v,u=np.mgrid[y0:min(bottom,y0+96),x:right].astype('f')
            z=self.depth(c,np.column_stack((u.ravel(),v.ravel())))
            rows.append(np.isfinite(z).reshape(u.shape))
        return np.vstack(rows).astype('uint8'),np.array([x,y])
def derive_slots(shell,datums,tip):
    slots={}
    for side in 'AB':
        p=datums[side]
        M,O=mm(p['xyz_columns']),mm(p['origin'])
        x=np.arange(-15.5,15.501,.025);y=np.arange(-4.0,4.001,.025)
        z=shell.scan(O,M,x,y,6,-1)
        count,labels,stats,cent=cv.connectedComponentsWithStats((z < -9).astype('uint8'),8)
        loc=[]
        for i,(u,v,w,h,area) in enumerate(stats):
            if not i or area<1000 or min(u,v)<=1 or (u+w)>=len(x)-1 or (v+h)>=len(y)-1:continue
            cx=x[0]+cent[i,0]*.025;cy=y[0]+cent[i,1]*.025
            loc.append([cx,cy,w*.025,h*.025])
        assert len(loc)==2,(side,loc)
        q=mm(sorted(loc))
        slots[side]=(O,M,q,O+np.c_[q[:,:2],np.full(len(q),tip)]@M.T)
    return slots
def derive_badge(shell,datum):
    O,M=mm(datum['mean_of_corners_mm']),mm(datum['axes_as_columns'])
    x=np.arange(-29,29.01,.05);y=np.arange(-14.5,14.51,.05)
    z=shell.scan(O,M,x,y,-12)
    # Estimate the lower continuous substrate by closing the narrow raised strokes.
    substrate=cv.morphologyEx(z.astype('f'),cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_ELLIPSE,(41,41)))
    mask=(substrate-z>.23).astype('uint8')
    count,labels,stats,cent=cv.connectedComponentsWithStats(mask)
    idx=1+np.argmax(stats[1:,2]*stats[1:,3])
    u,v,w,h,_=stats[idx]
    assert w>990 and h>430,(w,h)
    q=np.array([[u,v],[u+w-1,v],[u+w-1,v+h-1],[u,v+h-1]])
    exact=[]
    for a,b in q:
        vv,uu=np.nonzero(labels==idx)
        near=(abs(uu-a)<=8)&(abs(vv-b)<=8)
        exact.append([x[a],y[b],np.median(z[vv[near],uu[near]])])
    P=O+mm(exact)@M.T
    # Project the physically raised edges themselves, including the glyphs.
    strokes=[]
    for f in cv.findContours(mask,cv.RETR_LIST,cv.CHAIN_APPROX_NONE)[0]:
        if len(f)<15:continue
        a,b=f[:,0,:].T
        if np.any((a==0)|(b==0)|(a==len(x)-1)|(b==len(y)-1)):continue
        strokes.append(O+np.column_stack((x[a],y[b],z[b,a]))@M.T)
    return P,strokes,np.round(mm(exact),3)
def arc_on_shell(shell,c,tongue,uv):
    O,M=mm(tongue['origin_chord_between_shoulders']),mm(tongue['axes_as_columns'])
    def hit(px):
        ray=c.rays(px)
        z=shell.cast(c.C,ray)
        xyz=c.C+np.minimum(z[:,None],3000)*ray
        x,y,w=((xyz-O)@M).T
        return (abs(x)<25.5)&(y>5.)&(y<20.)&(abs(w)<5.),z
    xx=np.unique(np.r_[uv[:,0],np.arange(uv[:,0].min(),uv[:,0].max(),.8)])
    # Entire projected tip covers at most 130 px in height at these angles.
    yy=np.arange(np.floor(uv[:,1].min()-32),np.ceil(uv[:,1].max()+32),.8)
    gx,gy=np.meshgrid(xx,yy)
    ok,z=hit(np.c_[gx.ravel(),gy.ravel()])
    ok=ok.reshape(gx.shape)
    idx=ok.argmax(0)
    xx=xx[idx>0];ys=yy[idx[idx>0]]
    assert len(xx)>=.98*gx.shape[1]
    u=ys-.8;v=ys
    for _ in range(6):
        mid=(u+v)*.5;inside,z=hit(np.c_[xx,mid])
        v=np.where(inside,mid,v);u=np.where(inside,u,mid)
    y=(u+v)*.5;z=hit(np.c_[xx,v+.08])[1]
    assert np.isin(uv[:,0],xx).all()
    return np.c_[uv[:,0],np.interp(uv[:,0],xx,y)],np.c_[xx,y],np.interp(uv[:,0],xx,z)
def independent(obs,detail):
    for k in obs:
        known=detail['pose'][k]['frames'] if k in ('A','B') else (detail['interior']['nameplate']['img_uv'] if k=='badge' else detail['tongue_fit']['clicks'])
        assert not set(known)&set(obs[k]),k
def features(shell,obs,detail,cameras,slots):
    corners,strokes,local=derive_badge(shell,detail['interior']['nameplate'])
    print('STL badge corners',local.round(2).tolist(),flush=True)
    rows={}
    for k,group in obs.items():
        rows[k]={}
        for name,pts in group.items():
            if name not in cameras:raise KeyError(f'{name} is missing from the supplied camera map.')
            c=cameras[name];a=mm(pts)
            if k in ('A','B'):
                X=slots[k][3]
                X=X[np.argsort(c.project(X)[:,0])]
                b=c.project(X);poly=[];z=c.depth(X)
            elif k=='badge':
                order=np.argsort(c.project(corners)[:,1])
                top,bottom=[indices[np.argsort(c.project(corners[indices])[:,0])] for indices in (order[:2],order[2:])]
                X=corners[np.r_[top,bottom[::-1]]]
                b=c.project(X);poly=[c.project(f) for f in strokes]
                z=c.depth(X)
            else:
                b,line,z=arc_on_shell(shell,c,detail['tongue_fit'],a)
                poly=[line]
            e=a-b
            rows[k][name]=dict(obs=a,projection=b,delta=e,px=np.linalg.norm(e,axis=1),scale=c.per_pixel(z),paths=poly)
    return rows
def contour(shell,c,img,slots,interval=5):
    mask,offset=shell.roimask(c,img.shape)
    contour=max(cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_NONE)[0],key=cv.contourArea)[:,0,:]+offset
    lo=contour.min(0);span=np.ptp(contour,axis=0);mid=lo+.5*span
    # OpenCV external contour winding points to the left, in a y-down image.
    p=mm(contour)
    sm=gaussian_filter1d(p,4.0,axis=0,mode='wrap')
    t=np.roll(sm,-1,axis=0)-np.roll(sm,1,axis=0)
    t=t[::interval];p=p[::interval]
    normal=np.column_stack((-t[:,1],t[:,0]))/np.maximum(.001,np.linalg.norm(t,axis=1))[:,None]
    inside=np.isfinite(shell.depth(c,p-normal*1.6));outside=~np.isfinite(shell.depth(c,p+normal*1.6))
    valid=inside&outside
    lb,ub=np.full(len(p),-1.6),np.full(len(p),1.6)
    for _ in range(7):
        m=(lb+ub)*.5
        hits=np.isfinite(shell.depth(c,p+normal*m[:,None]))
        lb=np.where(hits,m,lb);ub=np.where(hits,ub,m)
    p=p+normal*((lb+ub)*.5)[:,None]
    z=shell.depth(c,p-normal*.15)
    valid&=np.isfinite(z)
    flags=np.full(len(p),'keep',dtype='U12')
    # External hardware and base overlap are not part of a bare-shell comparison.
    stand=(p[:,1]>lo[1]+.87*span[1])&(abs(p[:,0]-mid[0])<.245*span[0])
    flags[stand]='stand'
    for O,M,q,tips in slots.values():
        radius=23./c.per_pixel(c.depth(O))
        flags[np.linalg.norm(p-c.project([O]),axis=1)<radius]='hardware'
    flags[~valid]='ray'
    # Match the strongest physical red-to-neutral transition over the full strip,
    # without a prior favouring proximity to the projected edge.
    dd=np.arange(-36.,36.01,.5,dtype='f')
    XY=(p[:,None,:]+dd[None,:,None]*normal[:,None,:]).astype('f')
    y0,x0=np.maximum(0,lo[::-1].astype(int)-44)
    y1,x1=(lo+span)[::-1].astype(int)+45
    smoothed=cv.GaussianBlur(img[y0:y1,x0:x1],(5,5),.96).astype('f')
    signal=cv.remap(smoothed,XY-np.array([x0,y0],'f'),None,cv.INTER_LINEAR)
    B,G,R=signal.transpose(2,0,1)
    redness=R-.45*G-.55*B
    # Estimate the edge location at peak colour derivative using two-pixel baselines.
    dx=signal[:,4:]-signal[:,:-4]
    response=np.pad(np.sqrt(np.mean(dx**2,axis=2)),((0,0),(2,2)))
    prior=redness[:,:-16];post=redness[:,16:]
    outer=np.maximum.accumulate(redness[:,::-1],axis=1)[:,::-1][:,16:]
    ok=np.pad((prior>10.)&(prior-post>7.5)&(post<prior*.65)&(outer<np.maximum(11.,prior*.38)),((0,0),(8,8)))
    score=np.where(ok,response,0.)
    i=np.arange(len(p));j=np.argmax(score,axis=1)
    edge=score[i,j]
    other=np.max(np.where(abs(np.arange(len(dd))[None,:]-j[:,None])>12,score,0.),axis=1)
    ok=(flags=='keep')
    flags[ok&(edge<7)]='contrast'
    flags[ok&(edge>=7)&(other>.8*edge)]='ambiguous'
    j=np.clip(j,1,len(dd)-2)
    a,b,d=response[i,j-1],response[i,j],response[i,j+1]
    shift=.5*(a-d)/np.minimum(-.001,a-2*b+d)
    e=dd[j]+np.clip(shift,-.5,.5)*.5
    pos=p+normal*e[:,None]
    return dict(uv=p,obs=pos,normal=normal,signed=e,scale=c.per_pixel(z),flag=flags,strength=edge,contour=contour,lo=lo,span=span)
def stats(r):
    ok=r['flag']=='keep';d=r['signed'][ok];m=d*r['scale'][ok]
    med,q9,q95=np.percentile(abs(d),[50,90,95])
    mmmed,mm95=np.percentile(abs(m),[50,95])
    return [len(ok),ok.sum(),round(100*ok.mean(),1),round(np.median(d),3),round(med,3),round(q9,3),round(q95,3),round(mmmed,3),round(mm95,3)]
def screw_checks(observations,cameras,slots):
    """Triangulate only visible terminal centre points from fresh clicks.
    Forward-axis endpoints are explicitly separated from centres at the mounting plane."""
    result={}
    for label in ('A','B'):
        O,M,q,tips=slots[label]
        obs=observations[label]
        def multi(names):
            P=[];B=[]
            for n in names:
                c=cameras[n]
                d=c.rays(obs[n]).astype(float)
                d/=np.linalg.norm(d,axis=1)[:,None]
                A=np.eye(3)-d[:,:,None]*d[:,None,:]
                P.append(A);B.append(A@c.C)
            return np.linalg.solve(np.sum(P,axis=0),np.sum(B,axis=0)[:,:,None]).reshape(2,3)
        X=multi(list(obs))
        sample=[]
        for group in sorted({n[:3] for n in obs}):
            Y=multi([n for n in obs if not n.startswith(group+'/')])
            sample.append(float(np.linalg.norm(Y[0]-Y[1])))
        pitch=float(np.linalg.norm(X[0]-X[1]))
        result[label]={'slot_spacing_mm':float(np.linalg.norm(q[1,:2]-q[0,:2])),'visible_tip_spacing_mm':pitch,
                       'tip_xyz_mm':X.tolist(),'tip_in_slot_frame_mm':((X-O)@M).tolist(),
                       'leave_one_ring_out_spacing_mm':sample}
    return result
def summary(rows,edges):
    def collect(px,metric):
        return {'N':int(len(px)),'median_px':float(np.median(px)),'p95_px':float(np.percentile(px,95)),
                'median_equiv_mm':float(np.median(metric)),'p95_equiv_mm':float(np.percentile(metric,95))}
    S={}
    for k,g in rows.items():
        px=np.concatenate([r['px'] for r in g.values()])
        met=np.concatenate([r['px']*r['scale'] for r in g.values()])
        S[k]={'frames':len(g),**collect(px,met)}
    for group in ['214','215','216','217','218','all']:
        g={n:r for n,r in edges.items() if group=='all' or n[:3]==group}
        if not g:continue
        flags=np.concatenate([r['flag'] for r in g.values()])
        ok=flags=='keep'
        signed=np.concatenate([r['signed'] for r in g.values()])[ok]
        scale=np.concatenate([r['scale'] for r in g.values()])[ok]
        S[group]={'frames':len(g),'total':len(ok),'coverage_pct':float(100*ok.mean()),'signed_median_px':float(np.median(signed)),
                  'counts':{str(f):int(np.sum(flags==f)) for f in np.unique(flags)},**collect(abs(signed),abs(signed)*scale)}
    return S
def outputs(args):
    start=time.perf_counter();out=args.out
    out.mkdir(parents=True,exist_ok=True)
    model=Shell(args.stl)
    cams={n:Camera(v) for n,v in read(args.cams).items() if n[:3] in ('214','215','216','217','218')}
    d={k:read(args.local/(k+'.json')) for k in ['pose','interior','tongue_fit']}
    obs=read(args.clicks)
    independent(obs,d)
    slots=derive_slots(model,d['pose'],args.tip)
    rows=features(model,obs,d,cams,slots)
    screws=screw_checks(obs,cams,slots)
    print('Screws',screws,flush=True)
    names_used=[]
    for group in ('214','215','216','217','218'):
        ids=sorted(n for n in cams if n[:3]==group)
        names_used.extend(ids[::args.stride])
    names_used=sorted(set(names_used)|set(view_samples)|{"217/0004","217/0001","216/0023"})
    def one(n):return n,contour(model,cams[n],image(args.source,n),slots)
    import concurrent.futures as cf
    edges={}
    with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
        for n,r in pool.map(one,names_used):
            edges[n]=r
            if len(edges)%20==0:print(n,len(edges),round(time.perf_counter()-start,2),flush=True)
    s=summary(rows,edges)
    manifest={'version':args.label or args.stl.parent.parent.name,'model':str(args.stl.name),'model_sha256':sha(args.stl),
              'camera_set':args.cams.parent.name,'camera_sha256':sha(args.cams),'observations_sha256':sha(args.clicks),
              'z_tip_assumption_mm':args.tip,'stride':args.stride,'image_convention':'0-based pixel centres, x right, y down',
              'note':'2D re-projection into original JPEG, not a certificate of 3D accuracy. No cross-view ground-truth scale.',
              'metrics':s,'screws':screws}
    print('Metrics',s,flush=True)
    (out/'results.json').write_text(json.dumps(manifest,indent=2,allow_nan=False),encoding='utf8')
    with (out/'features.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(['feature','frame','index','photo_x','photo_y','model_u','model_v','photo_minus_model_u','photo_minus_model_v','residual_abs_px','mm_per_px','image_plane_abs_mm'])
        for k,v in rows.items():
            for n,r in v.items():
                for i,(a,b,e,p,z) in enumerate(zip(r['obs'],r['projection'],r['delta'],r['px'],r['scale'])):
                    writer.writerow([k,n,i+1,*np.round([*a,*b,*e,p,z,p*z],5)])
    with (out/'outline_views.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(['frame','all_samples','kept','coverage_pct','signed_median_px','abs_median_px','abs_p90_px','abs_p95_px','median_equiv_mm','p95_equiv_mm','hardware','stand','contrast','ambiguous','ray'])
        for n,r in edges.items():
            writer.writerow([n,*stats(r),*(int((r['flag']==g).sum()) for g in ('hardware','stand','contrast','ambiguous','ray'))])
    import gzip
    with gzip.open(out/'outline_samples.csv.gz','wt',encoding='utf8',newline='') as f:
        writer=csv.writer(f);writer.writerow(['frame','model_x','model_y','flag','photo_x','photo_y','photo_outward_minus_model_px','image_plane_signed_mm'])
        for n,r in edges.items():
            for p,q,e,z,k in zip(r['uv'],r['obs'],r['signed'],r['scale'],r['flag']):
                writer.writerow([n,*np.round(p,2),k,*([*np.round(q,2),round(float(e),3),round(float(e*z),3)] if k=='keep' else ['']*4)])
    return manifest,rows,edges
view_samples=['214/0048','215/0032','216/0012','217/0028','218/0010']
def parse():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stl',type=Path,default=ROOT/'candidate02'/'photo_frame'/'back.stl')
    p.add_argument('--cams',type=Path,default=ROOT/'pose'/'cameras.json')
    p.add_argument('--out',type=Path,default=HERE/'qc')
    p.add_argument('--local',type=Path,default=ROOT/'detail'/'local')
    p.add_argument('--source',type=Path,default=ROOT/'source')
    p.add_argument('--clicks',type=Path,default=HERE/'observations.json')
    p.add_argument('--label',default='')
    p.add_argument('--tip',type=float,default=5.61)
    p.add_argument('--stride',type=int,default=1,help='Use every nth camera plus the eight illustrated views')
    p.add_argument('--workers',type=int,default=2)
    return p.parse_args()
def write_report(a,m,rows,edges,detail_stats,relief):
    summary=m['metrics'];all_=summary['all'];counts=all_['counts']
    widths=m['screws']
    report=[
        '# 河妖后壳实拍回投复核',
        '',
        f"模型 **{m['version']}**　相机 **{m['camera_set']}**　外轮廓覆盖 **{all_['frames']}** 张照片。",
        '',
        f"从 {all_['total']:,} 个模型轮廓采样位置中，{all_['N']:,} 个能与实拍边缘匹配，占 {all_['coverage_pct']:.1f}%。这些匹配点的绝对偏差中位数为 **{all_['median_px']:.2f} px**，第 95 百分位为 **{all_['p95_px']:.2f} px**。按各点深度折算，分别约为 **{all_['median_equiv_mm']:.2f} mm** 与 **{all_['p95_equiv_mm']:.2f} mm**。这两个毫米值只描述像面偏差，不能当作三维加工公差。",
        '',
        '## 锁扣轴距与试装',
        '',
        '| 侧别 | STL 槽口中心距 | 端面三角化 | 两者差值 | 每次少用一个拍摄圈后的范围 |',
        '|---|---:|---:|---:|---:|'
    ]
    for k,q in widths.items():
        a1=q['slot_spacing_mm'];b=q['visible_tip_spacing_mm'];s=q['leave_one_ring_out_spacing_mm']
        report.append(f'| {k} | {a1:.2f} mm | {b:.2f} mm | {b-a1:+.2f} mm | {min(s):.2f}–{max(s):.2f} mm |')
    report.extend([
        '',
        '每侧采用 214 至 217 四个拍摄圈的 8 张照片，分别标注两根螺杆的可见端面中心，用相机射线最小二乘交会。端点距离与槽孔距离采用不同的数据来源。逐圈留出只能反映选图敏感性，无法涵盖尺寸标定、共同姿态误差、螺杆倾斜、反光或槽内滑动。',
        '',
        f"对 STL 沿安装法向投射 0.025 mm 间隔的平行光线，按透空区域求长槽中心。端面回投使用轴向高度 {m['z_tip_assumption_mm']:.2f} mm 作为装配假设，避免把金属端面当作塑料表面。该高度只用于二维回投，未参与上表的端面三角化。",
        '',
        '先量原扣的杆径、中心距、后板和切边余量。用低成本试件在真实扣件上验证两侧是否能同时落座，再检查闭合行程、舌片干涉和打印后变形。',
        '',
        '## 实拍对照图',
        '',
        '- [01　五个拍摄圈的轮廓叠合](01_outline.png)',
        '- [02　锁扣端面](02_latches.png)',
        '- [03　舌片与浮字框](03_details.png)',
        '- [04　上口两侧高点的固定窗口](04_rim.png)',
        '- [STL 字牌凸起区域](relief_mask.png)',
        '',
        '## 逐组绝对偏差',
        '',
        '| 对象 | 照片 | 有效点 | 采样有效率 | 中位 px | P95 px | 像面折算中位 mm | 像面折算 P95 mm |',
        '|---|---:|---:|---:|---:|---:|---:|---:|'
    ])
    for k,name in [('214','214 外轮廓'),('215','215 外轮廓'),('216','216 外轮廓'),('217','217 外轮廓'),('218','218 外轮廓'),('all','合计外轮廓'),('A','A 侧螺杆'),('B','B 侧螺杆'),('arc','舌片上缘'),('badge','浮字框四角')]:
        q=summary[k];coverage=f"{q['coverage_pct']:.1f}%" if 'coverage_pct' in q else '手工点读'
        report.append(f"| {name} | {q['frames']} | {q['N']:,} | {coverage} | {q['median_px']:.2f} | {q['p95_px']:.2f} | {q['median_equiv_mm']:.2f} | {q['p95_equiv_mm']:.2f} |")
    report.extend([
        '',
        '外轮廓合计按有效采样点汇总。相邻点受同一姿态和光照影响，不能把采样数当成相互独立的测量次数。P95 表示约 95% 有效样本的绝对偏差不超过该数值。',
        '',
        '## 上口局部偏差',
        '',
        '下表固定取景窗来自首轮候选的高偏差区域，专门检查两高点及过渡圆弧。正值表示照片边缘在模型外侧，负值表示偏向模型内部。两侧同时出现正负偏差时，中位数可能偏小。',
        '',
        '| 原片 | 有效点 | P10 px | P50 px | P90 px |',
        '|---|---:|---:|---:|---:|'
    ])
    for n,l,low,mid,high in detail_stats:report.append(f'| {n} | {l} | {low:+.2f} | {mid:+.2f} | {high:+.2f} |')
    report.extend([
        '',
        '## 浮字框实体抽检',
        '',
        '在字牌局部坐标沿外框中心线每 0.05 mm 取样，排除圆角和横梁交点。用两侧各 0.50 mm 处的平均高度估计局部基底。按低于 0.20 mm 标记较弱的样本，该阈值只用于筛查模型细节。图中的白色区域是相对基底突出的近似形状。',
        '',
        '| 框边 | 采样数 | 最小凸起 mm | 中位凸起 mm | 低于 0.20 mm |',
        '|---|---:|---:|---:|---:|'
    ])
    for k,title in [('top','上'),('bottom','下'),('left','左'),('right','右')]:
        q=relief['rails'][k]
        report.append(f"| {title} | {q['n']} | {q['min_mm']:.3f} | {q['median_mm']:.3f} | {q['weak_pct']:.1f}% |")
    report.extend([
        '',
        ('四边采样点均达到筛查高度。' if relief['no_weak_samples'] else '**存在局部低凸起样本，请查看 relief.json 中的区段并复核实体。**')+' 此检查针对模型表面。树脂、支撑和光固化过程仍会影响实际笔画和边缘。',
        '',
        '## 验证方法与局限',
        '',
        '1. 读取与 214–218 转台同坐标的二进制壳体 STL。用原相机矩阵、镜头畸变和位姿向网格投射光线。外轮廓以 1 px 光栅定位后，沿法向用二分法细化。全程未按各照片另做平移、旋转或缩放配准。',
        '2. 沿投影轮廓每 5 个轮廓像素抽样，以法向 ±36 px 的原始 JPEG 色彩剖面为依据，寻找从壳体暖色到中性背景的显著边缘。使用 0.5 px 采样和局部峰值插值。信号强度决定匹配位置，没有使用训练遮罩或拟合轮廓作为实拍观测。搜索窗本身限制了可检出的偏差。',
        f"3. 底座遮挡区排除 {counts.get('stand',0):,} 点，五金邻域排除 {counts.get('hardware',0):,} 点，低对比或色彩不符排除 {counts.get('contrast',0):,} 点，候选冲突排除 {counts.get('ambiguous',0):,} 点，射线无效排除 {counts.get('ray',0):,} 点。孔缘、反光、景深和背景变化可能造成误匹配。未测区不能据此推断一致。",
        '4. 新点读的位置不在各自部位原始定位表列出的照片中。螺杆取可见端面中心，浮字框取四个外角，舌片取 7 个固定横坐标处的上缘。对照位置从实际槽口、凸字表面和网格可见上缘读取。舌片只统计纵向差，其余点统计二维欧氏距离。浮字笔画和舌片背面厚度未用照片定量验收。',
        '5. 重投影使用同一批拍摄、共享的内外参及同一标尺，部分照片也用于几何建模。此项检查只验证照片与模型的一致性，无法替代外部独立量具。像面毫米值按局部深度除以焦距像素近似换算，未校正斜视缩短。标尺误差会按比例作用于距离，例如尺寸比例偏差 0.5% 时，20 mm 约差 0.10 mm，219 mm 约差 1.10 mm。此例仅说明灵敏度。',
        '',
        '## 追溯记录',
        '',
        f"- 模型文件 photo_frame/{m['model']}，SHA-256 {m['model_sha256']}。",
        f"- 相机参数 {m['camera_set']}/cameras.json，SHA-256 {m['camera_sha256']}。",
        f"- 重新点读 observations.json，SHA-256 {m['observations_sha256']}。",
        '- features.csv 含逐点原片与回投坐标。outline_views.csv 含逐帧分布，outline_samples.csv.gz 含逐点位置与排除标记。results.json 包含汇总、端面坐标和逐圈留出结果。'
    ])
    (a.out/'实拍回投与尺寸不确定度.md').write_text('\n'.join(report)+'\n',encoding='utf8')
def finish(a,m,rows,edges):
    import panels,relief
    panels.outline(m,edges,a)
    panels.features(m,rows,a,True)
    panels.features(m,rows,a,False)
    result=panels.ear_chart(m,edges,a)
    z=relief.run(a.stl,a.local,a.out)
    write_report(a,m,rows,edges,result,z)
if __name__=='__main__':
    args=parse()
    if args.workers<1 or args.stride<1:raise ValueError('workers and stride must be >= 1')
    finish(args,*outputs(args))
