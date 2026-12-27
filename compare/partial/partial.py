"""Partial turntable pose and transfer check for the flipped shell. Only writes beneath its own folder."""
from pathlib import Path
import argparse,csv,json,hashlib,sys,os
sys.dont_write_bytecode=True
os.environ.setdefault("OPENBLAS_NUM_THREADS","1")
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
for p in (ROOT/'libs', ROOT/'validation/libs',ROOT/'vents'):
    if p.is_dir():sys.path.insert(0,str(p))
import cv2 as cv,numpy as np
from scipy.spatial.transform import Rotation as Rot
from scipy.optimize import least_squares
from scipy.spatial.distance import cdist
import observe
cv.setNumThreads(1)
def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def write(p,z):
    Path(p).write_text(json.dumps(z,ensure_ascii=False,indent=1,allow_nan=False),encoding='utf8')
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
vec=lambda x:np.asarray(x,dtype=float)
def rz(d):return Rot.from_euler('z',d,degrees=True).as_matrix()
def tags_from_photo(im,xy):
    g=cv.cvtColor(im,cv.COLOR_BGR2GRAY);H,W=g.shape
    got={}
    for m in [cv.aruco.CORNER_REFINE_SUBPIX,cv.aruco.CORNER_REFINE_APRILTAG]:
        d=cv.aruco.DetectorParameters();d.cornerRefinementMethod=m;d.minMarkerPerimeterRate=.045;d.adaptiveThreshWinSizeStep=8;d.aprilTagQuadDecimate=1.5
        det=cv.aruco.ArucoDetector(cv.aruco.getPredefinedDictionary(cv.aruco.DICT_APRILTAG_36h11),d)
        corners,ids,_=det.detectMarkers(g)
        if ids is None:continue
        for k,c in zip(ids.flatten(),corners):
            idx=str(k);c=c.reshape(4,2).copy()
            if idx not in xy or c.min()<12 or c[:,0].max()>W-12 or c[:,1].max()>H-12:continue
            cv.cornerSubPix(g,c,(5,5),(-1,-1),(3,30,.01))
            got.setdefault(idx,c.round(3).tolist())
        if len(got)>=6:break
    return got
def get_data(a):
    xy=read(a.pose/'tag_xyz.json')
    path=a.out/'obs';path.mkdir(parents=True,exist_ok=True)
    keys=[];allobs=[];rings=[];vents=[];missing=[];meta={}
    for f in sorted((a.source/a.group).glob('????.jpg')):
        if not f.stem.isdigit():continue
        m=read(f.with_suffix('.json')) if f.with_suffix('.json').is_file() else {}
        t=m.get('tags',{})
        name=a.group+'/'+f.stem
        prev=path/(f.stem+'.json');sha=digest(f)
        if prev.exists() and (ob:=read(prev)).get('sha256')==sha and not a.refresh:pass
        else:
            im=cv.imdecode(np.fromfile(f,np.uint8),cv.IMREAD_COLOR)
            ob=observe.detect(im)
            ob['sha256']=sha
            ob['detected']=tags_from_photo(im,xy)
            write(prev,ob)
        dupe=[]
        for label,z in ob['detected'].items():
            if label in t:dupe.extend(np.linalg.norm(vec(z)-vec(t[label]),axis=1))
        obs=[(k,vec(xy[k]),vec(uv)) for k,uv in (t if t and not a.redetect else ob['detected']).items() if k in xy]
        if len(obs)<2:missing.append(name);continue
        keys.append(name);allobs.append(obs)
        rings.append(vec([x['p'] for x in ob['rings'] if x['q']>6.]).reshape(-1,2))
        vents.append(vec([x['p'] for x in ob['vents']]).reshape(-1,2))
        meta[name]={'time':m.get('time'),'sha256':sha,'tags':len(obs),'redetected_tags':len(ob['detected']),
                   'redetect_px':float(np.median(dupe)) if dupe else None,'rings':len(rings[-1]),'vents':len(vents[-1])}
    if not keys:raise ValueError('No frames with two supported AprilTags')
    return keys,allobs,rings,vents,missing,meta
def project(K,d,R,t,X):
    return cv.projectPoints(np.ascontiguousarray(X,dtype=float).reshape(-1,3),R,t,K,d)[0][:,0]
def cam_json(K,d,R,t):return dict(K=K.tolist(),dist=d.tolist(),R=R.tolist(),t=t.tolist())
def solve_disk(a,obs):
    reference=read(a.pose/'cameras.json')[a.reference+'/0001']
    K,d=vec(reference['K']),vec(reference['dist'])
    start_f=float(K[0,0])
    Rs=[];ts=[];X=[];UV=[];I=[];labels=[]
    for i,entries in enumerate(obs):
        xyz=np.vstack([v[1] for v in entries]);uv=np.vstack([v[2] for v in entries])
        ok,r,t=cv.solvePnP(xyz,uv,K,d,flags=cv.SOLVEPNP_ITERATIVE)
        assert ok and t[2]>0
        Rs.append(cv.Rodrigues(r)[0]);ts.append(t.ravel())
        X.extend(xyz);UV.extend(uv);I.extend([i]*len(xyz));labels.extend([v[0] for v in entries for j in range(4)])
    X,UV,I=vec(X),vec(UV),np.asarray(I)
    Rs=np.array(Rs);ts=np.array(ts)
    rel=Rs.transpose(0,2,1)@Rs[0]
    theta0=np.degrees(np.unwrap(np.arctan2(rel[:,1,0],rel[:,0,0])))
    v0=np.r_[Rot.from_matrix(Rs[0]).as_rotvec(),np.median(ts,axis=0),start_f,theta0[1:]]
    def pars(v):
        k=K.copy();k[0,0]=k[1,1]=v[6]
        th=np.r_[0,v[7:]]
        return k,Rot.from_rotvec(v[:3]).as_matrix()@rz(-th),v[3:6],th
    def resid(v):
        k,M,t,th=pars(v)
        xyz=np.einsum('nij,nj->ni',M[I],X)+t
        return project(k,d,np.eye(3),np.zeros(3),xyz)-UV
    def objective(v,use):
        return np.r_[resid(v)[use].ravel(),(v[6]-start_f)/55.]
    def optimize(seed,use):
        return least_squares(objective,seed,args=(use,),x_scale='jac',loss='soft_l1',f_scale=.7,max_nfev=42)
    o=optimize(v0,np.ones(len(X),bool))
    v=o.x;k,M,t,th=pars(v)
    e=np.linalg.norm(resid(v),axis=1)
    s=np.linalg.pinv(o.jac.T@o.jac)*np.mean(o.fun**2)
    # Hold out complete tag identities, not individual adjacent corners.
    leave=[]
    for lab in sorted(set(labels)):
        test=np.array(labels)==lab
        if np.bincount(I[~test],minlength=len(obs)).min()<8:continue
        sub=optimize(v,~test)
        leave.extend(np.linalg.norm(resid(sub.x)[test],axis=1))
    metrics=dict(lens_px=float(v[6]),prior_f_px=start_f,linearized_f_std_px=float(np.sqrt(s[6,6])),
        tag_corners=len(e),median_px=float(np.median(e)),p95_px=float(np.percentile(e,95)),max_px=float(e.max()),
        holdout_count=len(leave),holdout_median_px=float(np.median(leave)) if leave else None,
        holdout_p95_px=float(np.percentile(leave,95)) if leave else None,
        angles=th.tolist(),tilt_deg=float(-np.degrees(np.arcsin(M[0,2,2]))))
    print('Disk',metrics,flush=True)
    return k,d,M,t,th,[e[I==i] for i in range(len(obs))],metrics
def objects(a):
    with open(a.rings,encoding='utf-8-sig') as f:r=list(csv.DictReader(f))
    good=[q for q in r if q['side']=='outside' and int(q['good'])>=5 and float(q['median_px'])<1.8]
    X=vec([[q['x'],q['y'],q['z']] for q in good])
    v=read(a.vents)
    T=vec([q['center'] for q in v]);N=vec([q['n'] for q in v])
    return X,T,N,[int(q['id']) for q in good]
def matched(p,uv,limit):
    if len(uv)==0 or len(p)==0:return [],[],np.empty(0)
    D=cdist(p,uv);jj=D.argmin(1);ii=np.arange(len(p))
    e=D[ii,jj];ok=(D.argmin(0)[jj]==ii)&(e<limit)
    return ii[ok],jj[ok],e[ok]
def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--group',default='223');p.add_argument('--reference',default='222')
    p.add_argument('--pose',type=Path,default=ROOT/'pose_refine')
    p.add_argument('--source',type=Path,default=ROOT/'source')
    p.add_argument('--transform',type=Path,default=ROOT/'vents'/'B222_to_A.json')
    p.add_argument('--rings',type=Path,default=ROOT/'vents'/'A_validated_rings.csv')
    p.add_argument('--vents',type=Path,default=ROOT/'vents'/'A69_cad.json')
    p.add_argument('--stl',type=Path,default=ROOT/'candidate04'/'photo_frame'/'back.stl')
    p.add_argument('--out',type=Path)
    p.add_argument('--refresh',action='store_true')
    p.add_argument('--redetect',action=argparse.BooleanOptionalAction,default=True,help='Use new corner detections on the source JPEGs, default yes')
    a=p.parse_args();a.out=(a.out or HERE/('group'+a.group)).resolve()
    if not a.out.is_relative_to(HERE):raise ValueError('Reports must stay underneath compare/partial')
    return a
def tagres(obs,K,d,M,t):
    return [np.concatenate([np.linalg.norm(project(K,d,M[i],t,X)-uv,axis=1) for _,X,uv in row]) for i,row in enumerate(obs)]
def fit_rings(K,d,M,t,th,obs,rings,X,ids,U,D):
    Z=(X-D)@U
    X3=[];uv=[];which=[];labels=[];which_tag=[]
    for i,row in enumerate(obs):
        for lab,p,q in row:
            X3.extend(p);uv.extend(q);which.extend([i]*4);labels.extend([-1]*4);which_tag.extend([lab]*4)
        q=project(K,d,M[i],t,Z);u,v,r=matched(q,rings[i],6.)
        if len(u):
            X3.extend(Z[u]);uv.extend(rings[i][v]);which.extend([i]*len(u));labels.extend([ids[j] for j in u])
    X3,uv=vec(X3),vec(uv);which=np.asarray(which);labels=np.asarray(labels)
    if (labels>=0).sum()<9:return None
    start=np.r_[Rot.from_matrix(M[0]).as_rotvec(),t,K[0,0],th[1:]]
    def decode(v):
        k=K.copy();k[0,0]=k[1,1]=v[6]
        theta=np.r_[0.,v[7:]]
        return k,Rot.from_rotvec(v[:3]).as_matrix()@rz(-theta),v[3:6],theta
    def dp(v):
        k,M0,t0,_=decode(v);Y=np.einsum('nij,nj->ni',M0[which],X3)+t0
        return project(k,d,np.eye(3),np.zeros(3),Y)-uv
    def objective(v,keep):
        weight=np.where(labels[keep]<0,1.,.75)
        return np.r_[(dp(v)[keep]*weight[:,None]).ravel(),(v[6]-K[0,0])/55.]
    def fit(keep):
        return least_squares(objective,start,args=(keep,),x_scale='jac',loss='soft_l1',f_scale=.72,max_nfev=20).x
    v=fit(np.ones(len(labels),bool));k,m,t0,theta=decode(v)
    e=np.linalg.norm(dp(v),axis=1);e0=np.linalg.norm(dp(start),axis=1)
    hold=[]
    ids2=sorted(set(labels[labels>=0]))
    partitions=[ids2[i::min(8,len(ids2))] for i in range(min(8,len(ids2)))]
    for part in partitions:
        test=np.isin(labels,part)
        vsub=fit(~test)
        hold.extend(np.linalg.norm(dp(vsub)[test],axis=1))
    def stats(p):return [round(float(x),4) for x in np.percentile(p,[50,95])]
    score=dict(stable_ids=ids2,n_rings=int((labels>=0).sum()),lens_px=float(k[0,0]),tag_px=stats(e[labels<0]),
        prior_ring_px=stats(e0[labels>=0]),adjusted_ring_px=stats(e[labels>=0]),holdout_ring_px=stats(hold))
    print('Object',score,flush=True)
    score['stable_ids']=list(map(int,ids2))
    return k,m,t0,theta,score
def camera_A(k,d,R,t,U,D):
    r=R@U.T
    return cam_json(k,d,r,t-r@D)
def p50(v):return float(np.median(v)) if len(v) else None
def p95(v):return float(np.percentile(v,95)) if len(v) else None
def stat(v):return dict(n=len(v),median_px=p50(v),p95_px=p95(v))
def check_transfer(a,keys,obs,rings,vents,U,D,objects_A,candidate,mode,shell,slots,qc):
    X,T,N,ids=objects_A
    k,d,M,t,th=candidate
    eg=tagres(obs,k,d,M,t)
    disk={};aligned={};usable={};summary={};allrings=[];allvents=[];edges=[];detail=[]
    rows=[];montage=[]
    for i,n in enumerate(keys):
        rr=camera_A(k,d,M[i],t,U,D)
        c=qc.Camera(rr)
        q=c.project(X);b=c.project(T)
        ii,jj,er=matched(q,rings[i],6.)
        aa,bb,ev=matched(b,vents[i],12.)
        allrings.extend(er);allvents.extend(ev)
        img=qc.image(a.source,n)
        r=qc.contour(shell,c,img,slots)
        good=r['flag']=='keep'
        eo=abs(r['signed'][good])
        edges.extend(eo)
        st=qc.stats(r)
        ntag=len(obs[i])
        ok=bool(ntag>=3 and p95(eg[i])<2 and len(eo)>100 and st[2]>=40 and st[4]<2.5 and st[6]<6.5 and
               ((len(er)>=4 and p50(er)<2.5) or (len(ev)>=10 and p50(ev)<4.2)))
        extra=dict(angle=float(th[i]),n=ntag,err=p50(eg[i]),rings=len(ii),ring_px=p50(er),vents=len(aa),vent_px=p50(ev),
                   outline_px=p50(eo),outline_p95_px=p95(eo),method=mode)
        disk[n]=dict(cam_json(k,d,M[i],t),**extra)
        aligned[n]=dict(rr,**extra)
        if ok:usable[n]=aligned[n]
        rows.append([n,float(th[i]),ntag,p50(eg[i]),p95(eg[i]),len(ii),len(rings[i]),p50(er),p95(er),len(aa),len(vents[i]),p50(ev),p95(ev),len(eo),float(st[2]),p50(eo),p95(eo),int(ok)])
        for cat,ix,jx,pix,impt in [('ring',ii,jj,q,rings[i]),('vent',aa,bb,b,vents[i])]:
            for ip,jp in zip(ix,jx):
                detail.append([n,cat,ids[ip] if cat=='ring' else ip,*impt[jp],*pix[ip],float(np.linalg.norm(pix[ip]-impt[jp]))])
        for lab,Xt,Yt in obs[i]:
            P=project(k,d,M[i],t,Xt)
            for j in range(4):
                detail.append([n,'tag',lab+'_'+str(j),*Yt[j],*P[j],float(np.linalg.norm(Yt[j]-P[j]))])
        if i<6:
            cv.polylines(img,[r['contour'].astype('int32')],True,(240,220,0),3,cv.LINE_AA)
            for pos in q[ii]:cv.drawMarker(img,tuple(np.rint(pos).astype(int)),(240,220,0),cv.MARKER_CROSS,19,3,cv.LINE_AA)
            for pos in rings[i][jj]:cv.circle(img,tuple(np.rint(pos).astype(int)),14,(20,205,255),3,cv.LINE_AA)
            for pos in b[aa]:cv.drawMarker(img,tuple(np.rint(pos).astype(int)),(80,230,70),cv.MARKER_CROSS,15,2,cv.LINE_AA)
            for lab,p1,p2 in obs[i]:
                pr=project(k,d,M[i],t,p1)
                cv.polylines(img,[np.rint(pr).astype(np.int32)],True,(240,220,0),3,cv.LINE_AA)
                for pt in p2:cv.circle(img,tuple(np.rint(pt).astype(int)),5,(20,205,255),-1)
            cx,cy=np.rint(r['lo']+r['span']*.5).astype(int)
            y0=max(0,cy-625);x0=max(0,cx-650)
            piece=cv.resize(img[y0:y0+1900,x0:x0+1300],(520,760),interpolation=cv.INTER_AREA)
            block=np.full((852,520,3),[50,40,20],np.uint8)
            block[45:805]=piece
            cv.putText(block,n+f"   {th[i]:.3f} deg   {ntag} tags",(18,30),0,.69,(254,244,230),2,cv.LINE_AA)
            cv.putText(block,f"Median px   tag {p50(eg[i]):.2f}   shell {p50(eo):.2f}   vent "+(f'{p50(ev):.2f}' if len(ev) else '--'),(15,835),0,.54,(254,244,230),1,cv.LINE_AA)
            montage.append(block)
    summ=dict(tags=stat(np.concatenate(eg)),rings=stat(allrings),vents=stat(allvents),outline=stat(edges),usable=list(usable))
    print(mode,summ,flush=True)
    dest=a.out/mode;dest.mkdir(exist_ok=True)
    write(dest/'aligned.json',aligned);write(dest/'disk.json',disk);write(dest/'quality.json',summ)
    for filename,fields,data in [('views','name angle ntags tag_median_px tag_p95_px rings ring_candidates ring_median_px ring_p95_px vents vent_candidates vent_median_px vent_p95_px contour_n contour_coverage_pct contour_median_px contour_p95_px use',rows),
                                 ('landmarks','name type id photo_u photo_v projection_u projection_v error_px',detail)]:
        with (dest/(filename+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(fields.split());w.writerows(data)
    if montage:
        while len(montage)%3:montage.append(np.zeros_like(montage[0]))
        view=np.vstack([np.hstack(montage[i:i+3]) for i in range(0,len(montage),3)])
        cv.imencode('.jpg',view,[1,97])[1].tofile(dest/'check.jpg')
    return disk,aligned,usable,summ
def main(a):
    keys,obs,rings,vents,missing,meta=get_data(a)
    K,d,M,t,th,err,metrics=solve_disk(a,obs)
    pts=objects(a);X,T,N,ids=pts
    tr=read(a.transform);U,D=vec(tr['R']),vec(tr['t'])
    assert np.allclose(U@U.T,np.eye(3),atol=1e-6) and np.linalg.det(U)>.99999
    sys.path.insert(0,str(HERE.parent))
    import compare as qc
    shell=qc.Shell(a.stl)
    slots=qc.derive_slots(shell,read(ROOT/'detail/local/pose.json'),5.61)
    base=check_transfer(a,keys,obs,rings,vents,U,D,pts,(K,d,M,t,th),'board',shell,slots,qc)
    correction=fit_rings(K,d,M,t,th,obs,rings,X,ids,U,D)
    results={'board':base[3]};extra=None;use='board';choice=base
    if correction:
        k,m,t0,theta,extra=correction
        joint=check_transfer(a,keys,obs,rings,vents,U,D,pts,(k,d,m,t0,theta),'joint',shell,slots,qc)
        results['joint']=joint[3]
        # A transfer is altered only if both independent checks improve as well.
        if (len(joint[2])>=len(base[2]) and joint[3]['outline']['median_px']<base[3]['outline']['median_px']
             and joint[3]['vents']['median_px'] is not None and base[3]['vents']['median_px'] is not None
             and joint[3]['vents']['median_px']<=base[3]['vents']['median_px']
             and extra['holdout_ring_px'][0]<=extra['prior_ring_px'][0]):
            use='joint';choice=joint
    write(a.out/'cameras.json',choice[2])
    write(a.out/'disk_cameras.json',{n:x for n,x in choice[0].items() if n in choice[2]})
    write(a.out/'transform.json',dict(R=U.tolist(),t=D.tolist(),convention='world_A = R @ disk + t, column, mm',source=a.transform.name))
    answer=dict(group=a.group,n_input=len(keys)+len(missing),missing_tags=missing,chosen=use,
                accepted=list(choice[2]),rejected=[k for k in keys if k not in choice[2]],
                img_context=meta,detector='fresh' if a.redetect else 'ingest',board_fit=metrics,update=extra,checks=results,
                digest={p.name:digest(p) for p in [a.pose/'tag_xyz.json',a.pose/'cameras.json',a.transform,a.stl,a.rings,a.vents]})
    write(a.out/'summary.json',answer)
    print('Selected',use,'camera count',len(choice[2]),flush=True)
    return answer
def provenance(a,meta):
    corrections=[];redetected={}
    for name,entry in meta.items():
        f=a.source/(name+'.json')
        original=read(f).get('tags',{}) if f.exists() else {}
        detect=read(a.out/'obs'/(name[-4:]+'.json'))['detected']
        redetected[name]=detect
        for lab in original.keys()&detect.keys():
            for i,(p,q) in enumerate(zip(original[lab],detect[lab])):
                delta=float(np.linalg.norm(vec(p)-vec(q)))
                if delta>=1:
                    corrections.append([name,lab,i,*p,*q,delta])
    write(a.out/'rechecked_tags.json',redetected)
    with (a.out/'changed_corners.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['frame','tag','index0','initial_u','initial_v','rechecked_u','rechecked_v','distance_px']);w.writerows(corrections)
    return corrections
def report(a,outcome):
    changes=provenance(a,outcome['img_context'])
    b=outcome['board_fit'];select=outcome['chosen'];ang=b['angles'];use=outcome['accepted'];orig=outcome['checks']['board']
    def f(v):return '—' if v is None else f'{v:.3f}'
    lines=[f"# 第 {a.group} 组翻面相机定位与照片回投",'',
           f"本次读取 {outcome['n_input']} 张，建议采用 {len(use)} 张。选用 {select} 解。标签解相对首帧覆盖 {ang[-1]:.3f}°，焦距 {b['lens_px']:.2f} px，盘面俯角 {b['tilt_deg']:.3f}°。",'',
           '本批建议用已经转换到壳体 A 坐标的 cameras.json 补充翻面外侧视角。使用时另做前景遮罩，排除转盘、支撑和背景。单段视角不可独立推断一整圈的覆盖。','',
           '## 两种解的比较','',
           '| 拟合方法 | 评估对象 | 匹配数 | 中位偏差 px | P95 px |',
           '|---|---|---:|---:|---:|']
    for mode,z in outcome['checks'].items():
        label='仅标签' if mode=='board' else '标签与环标'
        for kind,label2 in [('tags','标签角点'),('rings','外壁环标中心'),('vents','通气孔中心'),('outline','壳体外轮廓')]:
            s=z[kind]
            lines.append(f"| {label} | {label2} | {s['n']} | {f(s['median_px'])} | {f(s['p95_px'])} |")
    lines.extend(['',f"逐个标签 ID 留出后，以未参与对应拟合的角点核对，偏差中位数为 {f(b['holdout_median_px'])} px，P95 为 {f(b['holdout_p95_px'])} px。直接从转台标定读盘面坐标，镜头主点和畸变沿用第 {a.reference} 组。每张先按实测标签做 PnP，再联合估计共享机位、焦距及每张的旋转角，未按等步长填帧。",'',
      '两种解均以同一个盘面至壳体刚体变换为前提。仅标签解完全不使用外壳点来调整位姿；对照解加入外壁环标作为约束。只有对照解的轮廓与孔心也改善、且螺环标记留出误差不升高时才改选。孔心来自可见的暗孔形状，透视、孔壁厚度与遮挡均会使照片质心偏离三维开口中心。'.replace('；','。').replace('螺环标记','外壁环标'),'',
      '## 图示与追溯','',
      '[实拍与投影对照](%s/check.jpg)显示本组前六张。青线标出模型轮廓与定位标签边缘，橙圈对应实拍环标，绿色十字对应已关联的通气孔投影。'%select,'',
      '图像坐标为已经按方向旋转的 2752 × 4128 像素 JPEG。原片初次提取与重检相差至少 1 px 的角点记录在 changed_corners.csv。角点索引从 0 开始。'])
    for n,lab,i,u,v,uu,vv,delta in changes[:8]:
        lines.append(f"- {n} 的 ID {lab}，角点 {i}。初次坐标 ({u:.2f}, {v:.2f})，复检 ({uu:.2f}, {vv:.2f})，相差 {delta:.2f} px。")
    lines.extend(['','views.csv 列出每帧有效匹配、轮廓覆盖和训练候选标志。训练筛选要求有足够的角点、轮廓和物体特征对应。相机参数的残差只代表本次影像中的一致性，不能推出实物毫米精度。',
                  '',f"标签不足的照片见 summary.json 中的 missing_tags，几何不合格的照片见 rejected。当前采用 {len(use)} 张，逐帧文件名和材料哈希均可由 summary.json 追踪。"])
    (a.out/'翻面相机复核.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
if __name__=='__main__':
    a=parser()
    report(a,main(a))

