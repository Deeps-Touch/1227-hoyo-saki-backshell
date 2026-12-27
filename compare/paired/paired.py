"""Freeze image-only silhouette observations first; project two photo-frame meshes along exactly the same normals."""
from pathlib import Path
import sys,os,json,csv,time,argparse,gzip,hashlib,concurrent.futures as cf
sys.dont_write_bytecode=True
os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent))
import compare as qc
from compare import Camera,Shell,mm,sha,image,read,gaussian_filter1d,np,cv
from PIL import Image,ImageDraw,ImageFont
cv.setNumThreads(1)
BASE=[0,0,195];WINDOW=32.
def jdump(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=1,allow_nan=False),encoding='utf8')
def median(v):return float(np.median(v)) if len(v) else None
def p95(v):return float(np.percentile(v,95)) if len(v) else None
def avg(v):return float(np.mean(v)) if len(v) else None
def ff(v,p=2):return '—' if v is None else f'{v:.{p}f}'
def local(p):
    dst=(p if p.is_absolute() else HERE/p).resolve()
    if not dst.is_relative_to(HERE) or dst==HERE:raise ValueError('Provide a subdirectory inside compare/paired for output.')
    return dst
def box(img,c):
    # Broad image crop determined solely by the existing physical scale of the scene and camera.
    u,v=c.project([BASE])[0]
    size=c.K[0,0]/c.depth(BASE)
    radius=np.ceil(181*size)
    l,t=np.maximum(0,np.floor([u-radius,v-radius]).astype(int))
    right,bottom=np.minimum(img.shape[1::-1],np.ceil([u+radius,v+radius]).astype(int))
    return int(l),int(t),int(right),int(bottom),size
def outline(img,c,locks,excl):
    l,t,r,b,size=box(img,c)
    roi=img[t:b,l:r];off=np.array([l,t])
    filtered=cv.GaussianBlur(roi,(5,5),1.0)
    B,G,R=cv.split(filtered.astype('float32'))
    warm=((R-G>4.5)&(R-B>10)&(G-B>0.)&(R>41)&(R-B<119)&(R-G<82))
    del B,G,R
    # Main foreground component from image colour. No model silhouette or training mask.
    base=cv.morphologyEx(warm.astype('uint8'),cv.MORPH_OPEN,cv.getStructuringElement(cv.MORPH_ELLIPSE,(5,5)))
    mask=cv.morphologyEx(base,cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_ELLIPSE,(17,17)))
    contours=cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_NONE)[0]
    if not contours:raise RuntimeError('No warm-coloured foreground')
    target=max(contours,key=cv.contourArea)
    if cv.contourArea(target)<.12*mask.size:raise RuntimeError('Warm-coloured foreground is too small to track')
    p0=target[:,0,:].astype('float64')+off
    lo=p0.min(0);span=np.ptp(p0,axis=0);mid=lo+.5*span
    p=gaussian_filter1d(p0,4.,axis=0,mode='wrap')
    direction=np.roll(p,-2,axis=0)-np.roll(p,2,axis=0)
    unit=np.column_stack((-direction[:,1],direction[:,0]))/np.maximum(.001,np.linalg.norm(direction,axis=1)[:,None])
    curve=(unit*np.roll(unit,-16,axis=0)).sum(1)
    curve=np.minimum(curve,np.roll(curve,16))
    pick=np.arange(0,len(p0),5)
    P=p[pick];normal=unit[pick];curve=curve[pick]
    flags=np.full(len(pick),'keep',dtype='U16')
    flags[(curve<.87)|(np.linalg.norm(normal,axis=1)<.97)]='corner'
    flags[(P[:,0]<l+20)|(P[:,0]>r-20)|(P[:,1]<t+20)|(P[:,1]>b-20)]='crop'
    # Sample a foreground-to-background colour transition on each image normal.
    steps=np.arange(-16,16.01,.5,dtype=np.float32)
    coords=P[:,None,:]+normal[:,None,:]*steps[None,:,None]-off
    sig=cv.remap(filtered,coords.astype('f'),None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE).astype('f')
    B,G,R=sig.transpose(2,0,1)
    hue=R-.45*G-.55*B
    high=np.maximum.accumulate(hue[:,::-1],axis=1)[:,::-1]
    pre,post=hue[:,:-16],hue[:,16:]
    passing=(pre>10)&(pre-post>7.5)&(post<.65*pre)&(high[:,16:]<np.maximum(11.,.38*pre))
    valid=np.pad(passing,((0,0),(8,8)))
    weight=np.pad(np.sqrt(np.mean((sig[:,4:]-sig[:,:-4])**2,axis=2)),((0,0),(2,2)))
    response=np.where(valid,weight,0.)
    ix=np.arange(len(P));ixy=np.argmax(response,axis=1)
    peak=response[ix,ixy];other=np.max(np.where(abs(np.arange(len(steps))[None,:]-ixy[:,None])>10,response,0.),axis=1)
    flags[(flags=='keep')&(peak<8.)]='contrast'
    flags[(flags=='keep')&(other>=.78*peak)]='ambiguous'
    j=np.clip(ixy,1,len(steps)-2)
    x,y,z=weight[ix,j-1],weight[ix,j],weight[ix,j+1]
    correction=np.clip(.5*(x-z)/np.minimum(-.001,x-2*y+z),-.5,.5)
    shift=steps[j]+.5*correction
    P=P+normal*shift[:,None]
    # Reject likely background texture and abrupt breaks; specular highlights typically fail this check.
    blend=np.median(sig[:,1:12],axis=1)
    bio=(blend[:,2]-blend[:,0]>112)|(blend[:,2]-blend[:,1]>74)|(blend[:,1]-blend[:,0]<0)
    flags[(flags=='keep')&bio]='chroma'
    # A high-contrast second edge on the exterior side is commonly a black/white
    # turntable marker or textured occluder. Detect this before loading either STL.
    luminance=sig.mean(2);beyond=np.arange(len(steps))[None,:]>=j[:,None]+7
    variation=np.max(np.where(beyond,luminance,-500),axis=1)-np.min(np.where(beyond,luminance,500),axis=1)
    flags[(flags=='keep')&(variation>48.)]='back_texture'
    mount=c.project([[-10,-16,315.]])[0]
    h=(P[:,1]>mount[1]-27*size)&(abs(P[:,0]-mount[0])<76*size)
    flags[h]='support'
    for O in locks:
        rad=25./c.per_pixel(c.depth(O))
        flags[np.linalg.norm(P-c.project([O]),axis=1)<rad]='hardware'
    for poly in excl:
        contour=np.asarray(poly,dtype='float32').reshape(-1,1,2)
        inside=[cv.pointPolygonTest(contour,tuple(x),False)>=0 for x in P]
        flags[np.array(inside)]='user_mask'
    return {'photo':P,'normal':normal,'lo':lo,'span':span,'flag':flags,'peak':peak}
def preflight(key,a,raw,locks,exclusions):
    path=a.source/(key+'.jpg')
    digest=sha(path);cam=raw[key];c=Camera(cam)
    cfg=hashlib.sha256(json.dumps([digest,cam,locks,exclusions.get(key,[]),'v5'],sort_keys=True).encode()).hexdigest()
    cache=a.out/'frozen'/(key.replace('/','_')+'.npz')
    if cache.exists() and not a.refresh:
        with np.load(cache,allow_pickle=False) as f:
            if str(f['identity'])==cfg:return {k:f[k] for k in f.files}
    r=outline(image(a.source,key),c,locks,exclusions.get(key,[]))
    r['identity']=np.array(cfg);r['jpeg']=np.array(digest)
    np.savez_compressed(cache,**r)
    return r
def project_edge(shell,c,P,normal):
    # Search along a fixed image normal in both directions. Choose the outermost
    # solid-to-empty transition; through-hole boundaries must not count as the rim.
    q=np.arange(-WINDOW,WINDOW+.01,2.0)
    pix=P[:,None,:]+normal[:,None,:]*q[None,:,None]
    inside=np.isfinite(shell.depth(c,pix.reshape(-1,2))).reshape(pix.shape[:2])
    # A single hit at a thin edge can be real; do not erode thin objects here.
    ix=(inside.shape[1]-1)-np.argmax(inside[:,::-1],axis=1)
    valid=inside.any(1)&~inside[:,-1]
    ix=np.clip(ix,0,len(q)-2);lb=q[ix];ub=q[ix+1]
    for _ in range(7):
        mid=(lb+ub)*.5;ok=np.isfinite(shell.depth(c,P+normal*mid[:,None]))
        lb=np.where(ok,mid,lb);ub=np.where(ok,ub,mid)
    model=P+normal*lb[:,None]
    rays=c.rays(model)
    depth=shell.cast(c.C,rays)
    valid&=np.isfinite(depth)
    signed=np.where(valid,-(lb+ub)*.5,np.nan)
    xyz=c.C+rays*np.where(valid,depth,np.nan)[:,None]
    return signed,xyz
def pair(row,c,A,B):
    sel=np.where(row['flag']=='keep')[0]
    if not len(sel):
        return dict(idx=sel,ea=np.zeros(0),eb=np.zeros(0),good=np.zeros(0,dtype=bool),xyz=np.zeros((0,3)),scale=np.zeros(0),azimuth=np.zeros(0))
    P=row['photo'][sel];normal=row['normal'][sel]
    ea,X=project_edge(A,c,P,normal)
    if B is A:eb,Y=ea,X
    elif B is None:eb,Y=np.full_like(ea,np.nan),np.full_like(X,np.nan)
    else:eb,Y=project_edge(B,c,P,normal)
    both=np.isfinite(ea)&(np.isfinite(eb) if B is not None else True)
    Q=.5*(X+Y) if B is not None else X
    scale=c.per_pixel(c.depth(Q));azimuth=np.rad2deg(np.arctan2(Q[:,1],Q[:,0]))%360
    return dict(idx=sel,ea=ea,eb=eb,good=both,xyz=Q,scale=scale,azimuth=azimuth)
def aggregate(d,g,has_b=True):
    a=d['ea'][g];b=d['eb'][g];ok=d['good'][g];scale=d['scale'][g][ok]
    val={'eligible':int(len(a)),'common':int(ok.sum()),'fraction':float(np.mean(ok)) if len(ok) else None}
    for k,r in [('a',a),('b',b)]:
        if k=='b' and not has_b:continue
        er=r[ok];absolute=np.abs(er)
        val[k]=dict(missed=int(np.sum(~np.isfinite(r))),signed_px=median(er),median_px=median(absolute),p95_px=p95(absolute),mae_px=avg(absolute),
                    median_equiv_mm=median(absolute*scale),p95_equiv_mm=p95(absolute*scale),signed_equiv_mm=median(er*scale),
                    penalized_mae_px=avg(np.nan_to_num(abs(r),nan=WINDOW)))
    if has_b and ok.any():
        q=abs(b[ok])-abs(a[ok])
        val.update(delta_mae_px=avg(q),delta_median_px=median(q),share_b_better=float((q<-.1).mean()),
                   share_a_better=float((q>.1).mean()),share_close=float((abs(q)<=.1).mean()),
                   median_shape_shift_px=median(abs(b[ok]-a[ok])),delta_p95_px=val['b']['p95_px']-val['a']['p95_px'])
    return val
def parse():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cams',type=Path,default=ROOT/'aligned2/cameras.json')
    p.add_argument('--source',type=Path,default=ROOT/'source')
    p.add_argument('--a',type=Path,default=ROOT/'v1/photo_frame/back.stl')
    p.add_argument('--b',type=Path,default=ROOT/'v2/photo_frame/back.stl')
    p.add_argument('--single',action='store_true',help='Check only the first model. Freeze image observations before designing an update.')
    p.add_argument('--groups',nargs='+',default=['223','224','225'])
    p.add_argument('--out',type=Path,default=Path('results'),help='Folder name beneath this script')
    p.add_argument('--exclude',type=Path,help='JSON of manually rejected polygons in full-res pixel coordinates')
    p.add_argument('--stride',type=int,default=1)
    p.add_argument('--workers',type=int,default=3)
    p.add_argument('--new-only',action='store_true',help='Exclude the six prior 223 views listed in prior_views.json')
    p.add_argument('--omit',nargs='+',default=[],help='Additional file keys to skip if a hand or other object obscures most of the shell')
    p.add_argument('--refresh',action='store_true')
    p.add_argument('--test',action='store_true',help='Label the report as a method check, not new evidence')
    a=p.parse_args();a.out=local(a.out)
    if a.single:a.b=None
    if a.stride<1 or a.workers<1:raise ValueError('Positive workers and stride required.')
    return a
def run(a):
    start=time.perf_counter()
    (a.out/'frozen').mkdir(parents=True,exist_ok=True)
    raw=read(a.cams);locks=[e['origin'] for e in read(ROOT/'detail/local/pose.json').values()];excl=read(a.exclude) if a.exclude else {}
    keys=[];missing=[];skipped=[];omitted=[]
    omit=set(a.omit)
    if a.new_only:omit.update(read(HERE/'prior_views.json')['frames'])
    for g in a.groups:
        candidates=sorted(n for n in raw if n.startswith(g+'/'))
        omitted.extend(n for n in candidates if n in omit)
        frames=[n for n in candidates if n not in omit][::a.stride]
        if not frames:missing.append(g)
        for n in frames:
            if (a.source/(n+'.jpg')).is_file():keys.append(n)
            else:skipped.append(n)
    if not keys:raise ValueError('None of these camera groups have eligible source photographs. Check --new-only and --groups.')
    with cf.ThreadPoolExecutor(max_workers=a.workers) as pool:
        obs=dict(zip(keys,pool.map(lambda n:preflight(n,a,raw,locks,excl),keys)))
        frozen={n:dict(sha256_jpeg=str(v['jpeg']),sha256_points=hashlib.sha256(v['photo'].tobytes()+v['normal'].tobytes()+v['flag'].tobytes()).hexdigest(),
                       n=len(v['photo']),eligible=int((v['flag']=='keep').sum()),flags={str(k):int((v['flag']==k).sum()) for k in np.unique(v['flag'])}) for n,v in obs.items()}
        jdump(a.out/'frozen_points.json',frozen)
        print('Frozen',len(keys),'views in',round(time.perf_counter()-start,2),'seconds',flush=True)
        # The mesh files are first read only after the image samples and exclusions have been frozen.
        A=Shell(a.a);sha_a=sha(a.a);sha_b=sha(a.b) if a.b else None
        B=(A if sha_b==sha_a else Shell(a.b)) if a.b else None
        cams={n:Camera(raw[n]) for n in keys}
        paired=dict(zip(keys,pool.map(lambda n:pair(obs[n],cams[n],A,B),keys)))
    for key,r in paired.items():
        r['frame']=np.full(len(r['idx']),key,dtype='U16')
        r['view']=np.full(len(r['idx']),np.rad2deg(np.arctan2(cams[key].C[1],cams[key].C[0]))%360)
    allrows={k:np.concatenate([r[k] for r in paired.values()]) for k in paired[keys[0]]}
    metrics={n:aggregate(r,slice(None),B is not None) for n,r in paired.items()}
    global_=aggregate(allrows,slice(None),B is not None)
    groups={g:aggregate(allrows,np.char.startswith(allrows['frame'],g+'/'),B is not None) for g in a.groups if any(n.startswith(g+'/') for n in keys)}
    output={'a':a.a.parent.parent.name,'b':a.b.parent.parent.name if a.b else None,'a_sha256':sha_a,'b_sha256':sha_b,
            'cameras_sha256':sha(a.cams),'frozen_sha256':sha(a.out/'frozen_points.json'),'n_views':len(keys),'unavailable':missing,
            'omitted':omitted,'new_only':a.new_only,'missing_files':skipped,'stride':a.stride,'test_only':a.test,'all':global_,'groups':groups,'views':metrics}
    print('Total',global_,'seconds',round(time.perf_counter()-start,2),flush=True)
    return output,obs,paired,allrows
def linearize(stats):
    row={}
    for key,val in stats.items():
        if isinstance(val,dict):row.update({key+'_'+k:v for k,v in val.items()})
        else:row[key]=val
    return row
def save_csv(dest,rows):
    if not rows:return
    fields=dict.fromkeys(col for row in rows for col in row)
    with dest.open('w',encoding='utf-8-sig',newline='') as handle:
        w=csv.DictWriter(handle,fieldnames=list(fields));w.writeheader()
        for x in rows:w.writerow({k:round(float(v),5) if isinstance(v,(float,np.floating)) else v for k,v in x.items()})
def spatial(d,has_b):
    good=d['good'];frame=d['frame'][good]
    Z=d['xyz'][good,2];az=d['azimuth'][good];scale=d['scale'][good]
    sector=100*(az//20).astype(int)+(Z//20).astype(int)
    records=[]
    for key in np.unique(sector):
        at=np.flatnonzero(sector==key)
        if len(at)<3:continue
        bins={n:at[frame[at]==n] for n in np.unique(frame[at])}
        bins={n:ix for n,ix in bins.items() if len(ix)>=3}
        if not bins:continue
        row={'azimuth_start_deg':int(key//100*20),'z_start_mm':int(key%100*20),'n_common':int(len(at)),
             'n_views':len(bins),'groups':'+'.join(sorted({n[:3] for n in bins}))}
        for title in ('a','b') if has_b else ('a',):
            e=d['e'+title][good];signed=e*scale
            f=np.array([np.median(signed[idx]) for idx in bins.values()])
            s=np.sign(np.median(f))
            agree=float(np.mean(np.sign(f)==s))
            group_votes=[np.median([f[i] for i,n in enumerate(bins) if n[:3]==g]) for g in row['groups'].split('+')]
            multi=bool(len(group_votes)>1 and np.all(np.asarray(group_votes)*s>.30))
            med=median(f)
            flag='watch' if len(f)>=4 and abs(med)>=.50 and agree>=.8 else 'none'
            if multi and flag=='watch':flag='repeat'
            row.update({title+'_median_frame_signed_mm':med,title+'_median_abs_px':median(abs(e[at])),title+'_p95_px':p95(abs(e[at])),
                        title+'_same_direction_fraction':agree,title+'_review':flag})
        row['example']=list(bins)[int(np.argmax(abs(f)))]
        records.append(row)
    k='b' if has_b else 'a'
    return sorted(records,key=lambda x:(['repeat','watch','none'].index(x[k+'_review']),-x['n_views'],-abs(x[k+'_median_frame_signed_mm'])))
def region_summary(d,has_b):
    ok=d['good'];z=d['xyz'][:,2];az=d['azimuth']
    domes=(z>=240)&((az<=43)|(az>=344)|((az>=76)&(az<=128)))
    regions={'壳顶':ok&(z<110),'上弧':ok&(z>=110)&(z<160),'侧壁':ok&(z>=160)&(z<210),
             '近口侧壁':ok&(z>=210)&(z<240),'两侧高点':ok&domes,'其余口缘':ok&(z>=240)&~domes}
    return {k:aggregate(d,ix,has_b) for k,ix in regions.items() if np.any(ix)}
def process(a,out,obs,paired,d):
    has_b=bool(a.b);k='b' if has_b else 'a';keys=list(obs)
    metrics=out['views'];cells=spatial(d,has_b)
    out['regions']=region_summary(d,has_b)
    out['repeated']=[z for z in cells if z[k+'_review']=='repeat']
    out['watch']=[z for z in cells if z[k+'_review']=='watch']
    out['quality_flags']=[]
    total=0
    for n,r in metrics.items():
        r['observations']=len(obs[n]['photo']);total+=r['observations']
        flags=[]
        if r['eligible']<180 or r['eligible']<.30*r['observations']:flags.append('low_coverage')
        if r['fraction'] is None or r['fraction']<.97:flags.append('not_matched')
        for model in ('a','b') if has_b else ('a',):
            if r[model]['p95_px'] is None or r[model]['p95_px']>5.:flags.append(model+'_large_tail')
        if flags:out['quality_flags'].append(n)
        r['checks']='+'.join(flags)
    out['contour_samples']=total
    if has_b:
        delta=np.array([q['delta_mae_px'] for q in metrics.values() if 'delta_mae_px' in q])
        group_votes={k:q.get('delta_mae_px') for k,q in out['groups'].items()}
        out['frames_winner']={'B':int(np.sum(delta<-.05)),'A':int(np.sum(delta>.05)),'close':int(np.sum(abs(delta)<=.05))}
        out['mean_frame_delta_px']=avg(delta)
        out['height_votes']=group_votes
    save_csv(a.out/'spatial.csv',cells)
    save_csv(a.out/'views.csv',[dict(frame=n,**linearize(v)) for n,v in metrics.items()])
    save_csv(a.out/'regions.csv',[dict(region=n,**linearize(v)) for n,v in out['regions'].items()])
    with gzip.open(a.out/'samples.csv.gz','wt',encoding='utf8',newline='') as f:
        w=csv.writer(f);w.writerow(['frame','index','photo_x','photo_y','normal_x','normal_y','selection','a_photo_minus_model_px','b_photo_minus_model_px','paired','world_x','world_y','world_z','approx_scale_mm_px'])
        for n,row in obs.items():
            q=paired[n];p=row['photo'];base=np.round(np.c_[p,row['normal']],5)
            values=np.full((len(p),6),np.nan)
            values[q['idx']]=np.c_[q['ea'],q['eb'],q['xyz'],q['scale']]
            vals=np.round(values,5)
            for i,v in enumerate(base):
                x,y,*z=vals[i].tolist()
                w.writerow([n,i,*v.tolist(),row['flag'][i],'' if x!=x else x,'' if y!=y else y,int(z[-1]==z[-1]),*['' if u!=u else u for u in z]])
    jdump(a.out/'results.json',out)
    return out
def judge(out):
    s=out['all'];b=out['b'];red=len(out['repeated']);amber=len(out['watch'])
    if s['common']==0:return '没有可用于估计偏差的共同观测，先核对输入坐标。'
    if s['fraction']<.96 or len(out['quality_flags'])>out['n_views']*.20:baseline='部分视图匹配不足，优先检查遮挡、位姿和翻面变换。'
    elif red:baseline=f'发现 {red} 个跨组同向偏差区域，请先对照原图，再决定是否局部修形。'
    elif len(out['groups'])<2:baseline='当前只覆盖一组高度，无法据此判定多高度重复偏差。'
    elif amber:baseline=f'有 {amber} 个区域需要复核，尚无达到跨高度筛查条件的同向偏差。'
    else:baseline='已覆盖区域未发现跨高度重复的显著同向偏差，暂不建议仅凭这些轮廓修形。'
    if not b:return baseline
    dv=out['mean_frame_delta_px'];tail=s['delta_p95_px'];pen=s['b']['penalized_mae_px']-s['a']['penalized_mae_px']
    if out['a_sha256']==out['b_sha256']:choice='两个输入的模型文件内容完全一致。'
    elif dv<-.05 and tail<=.10 and pen<0:choice='在这批视图上，B 的整体误差较低。'
    elif dv>.05 and tail>=-.10 and pen>0:choice='在这批视图上，A 的整体误差较低。'
    elif abs(dv)<=.05 and abs(tail)<=.10:choice='两版在当前视图上的外轮廓差异很小。'
    else:choice='平均误差、尾部偏差或漏配给出的结果不一致，需要逐组查看。'
    return choice+baseline
def report(a,out):
    has_b=bool(a.b);main=out['all'];k='b' if has_b else 'a'
    title='河妖后壳同点轮廓核对'
    if out['test_only']:title+='　流程验证'
    rows=['# '+title,'']
    if out['test_only']:rows.extend(['**这是对照方法验证。所选照片可能已用于建模，不作为新增高度的独立证据。**',''])
    rows.extend([f"模型 A 为 **{out['a']}**。"+(f"模型 B 为 **{out['b']}**。" if has_b else '')+f"共 {out['n_views']} 张照片，来自第 {'、'.join(out['groups'])} 组。",'',
      judge(out),'',f"原片轮廓共 {out['contour_samples']:,} 个采样位置，剔除遮挡、低对比和不稳定区后固定 {main['eligible']:,} 个观测位置。实际参与误差统计的共同位置为 {main['common']:,} 个。",
      '', '[原图及投影局部对照](comparison.png)　[逐帧结果](views.csv)　[空间区段](spatial.csv)',''])
    if out['omitted']:rows.extend(['已提前排除 '+str(len(out['omitted']))+' 张，包括 '+'、'.join(out['omitted'][:12])+'。',''])
    if out['new_only']:rows.extend(['已避开首批 223 组的六张相机视图。新增照片是否参与后续曲面修形，需以各模型的生成记录为准。',''])
    if out['unavailable'] or out['missing_files']:rows.extend([f"未找到的组别为 {'、'.join(out['unavailable']) or '无'}，有相机参数但未找到照片的数量为 {len(out['missing_files'])}。",''])
    def table(samples):
        lines=['| 范围 | 版本 | 共同点数 | 无交点 | 中位 px | P95 px | 平均绝对 px | 计入漏配 px | 有符号中位 px | 像面折算中位 mm |','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for name,s in samples:
            for letter in ('a','b') if has_b else ('a',):
                q=s[letter]
                lines.append(f"| {name} | {letter.upper()} | {s['common']:,} | {q['missed']} | {ff(q['median_px'])} | {ff(q['p95_px'])} | {ff(q['mae_px'])} | {ff(q['penalized_mae_px'])} | {ff(q['signed_px'])} | {ff(q['median_equiv_mm'])} |")
        return lines
    rows.extend(['## 按拍摄组核对','',*table([('合计',main),*out['groups'].items()]),''])
    if has_b:
        votes=out['frames_winner']
        rows.extend([f"逐张计算平均绝对偏差再等权汇总，B 减 A 为 {ff(out['mean_frame_delta_px'],3)} px。以 0.05 px 作为区分阈值，B 较低 {votes['B']} 张，A 较低 {votes['A']} 张，接近 {votes['close']} 张。该阈值用于读表，不代表加工精度。",''])
    rows.extend(['## 按位置核对','',*table(out['regions'].items()),'',
        '分区只使用两版都有交点的观测。按 A 系世界坐标的 Z 高度划分，依次使用 110、160、210、240 mm 分界。Z ≥ 240 mm 时，以方位角 344°–43° 和 76°–128° 标记两侧高点。这里的 Z 是转台坐标高度，照片中的上下会随翻面而变化。','',
        '## 重复偏差与异常视图','',
        '正值表示照片边缘沿外法向超出模型投影，负值表示在投影内侧。按 20° 方位和 20 mm 高度分格，每帧同格至少 3 点，先求帧内中位数。至少 4 张、方向一致率达到 80%、有符号中位量值达到 0.50 mm 时标为待核对。若两组或更多拍摄高度的组内中位值还都同向超过 0.30 mm，则标为跨组重复。这是挑选复查位置的尺度，无法替代实物尺寸测量。',''])
    alerts=out['repeated']+out['watch']
    if alerts:
        rows.extend(['| 类型 | 方位区间起点 | Z 区间起点 | 视图 | 组别 | 像面偏差 mm | 例图 |','|---|---:|---:|---:|---|---:|---|'])
        for cell in alerts[:16]:
            label='跨组' if cell[k+'_review']=='repeat' else '待核对'
            rows.append(f"| {label} | {cell['azimuth_start_deg']}° | {cell['z_start_mm']} | {cell['n_views']} | {cell['groups']} | {ff(cell[k+'_median_frame_signed_mm'])} | {cell['example']} |")
        rows.append('')
    rows.extend([f"需要优先查看相机配准或遮挡的照片共 {len(out['quality_flags'])} 张。"+('包括 '+'、'.join(out['quality_flags'][:12])+'。' if out['quality_flags'] else ''),'',
        '## 方法与限制','',
        '1. 从未加训练遮罩的原 JPEG 提取最大暖色连通区域，约每 5 个边界像素取一点。沿图像法向检查颜色过渡并细化边缘坐标。先把观测点、法向和排除标记写入 frozen 目录并记录哈希，再打开两份 STL。两版共用相机和观测点，未按单张照片重新拟合。','2. 排除扣件中心半径约 25 mm 和支撑邻域、过强弯折、弱对比、外侧强纹理及多解边缘。检查 review 目录的全组缩略图，手、支架或偏色背景若混入，可用同一个像素多边形排除后重跑。画面中未被排除的手与树脂可能颜色相近，自动流程不能保证完全识别。','3. 沿每条固定法向在 ±32 px 内投射光线，取实体最外侧交界并二分细化。只在双方都能命中时比较对应距离，同时报告各自漏配率。计入漏配的均值按每次失配计 32 px，避免仅靠减少共同点降低平均误差。','4. 空间格由切线接触点近似定位。毫米数按对应深度与像素焦距折算，只表示像面量级。轮廓约束不了视线方向的深度、隐蔽内壁和槽孔。频繁重叠的相邻照片不等于独立测量。','5. 观测点选择不使用 STL，但相机、标记和拍摄素材可能与拟合共享。若新照片已参与修形，请将结果视为回投一致性检查。要验证未见视角，请在修形前保留完整拍摄组并固定相机。','',
        f"模型 A　{out['a_sha256']}",f"模型 B　{out['b_sha256'] or '未指定'}",f"相机　{out['cameras_sha256']}",f"观测点清单　{out['frozen_sha256']}"])
    (a.out/'同点轮廓对照.md').write_text('\n'.join(rows)+'\n',encoding='utf8')
def small_view(a,n,o):
    data=np.fromfile(a.source/(n+'.jpg'),np.uint8)
    im=cv.imdecode(data,cv.IMREAD_REDUCED_COLOR_4|cv.IMREAD_IGNORE_ORIENTATION)
    centre=o['lo']+.5*o['span']
    size=285./max(o['span'])
    off=np.array([160,160])-centre*size
    M=np.array([[4*size,0,off[0]+1.5*size],[0,4*size,off[1]+1.5*size]])
    out=cv.warpAffine(im,M,(320,320),flags=cv.INTER_LINEAR)
    return out,lambda P:P*size+off
def review(a,out,obs):
    review=a.out/'review';review.mkdir(exist_ok=True)
    def make(n):
        o=obs[n];im,project=small_view(a,n,o)
        for p,j in zip(project(o['photo']),o['flag']):
            colour=(35,238,158) if j=='keep' else (0,150,255)
            cv.circle(im,tuple(np.rint(p).astype(int)),1,colour,-1,cv.LINE_AA)
        panel=np.full((354,320,3),(49,39,24),np.uint8)
        panel[:320]=im
        cv.putText(panel,n,(9,344),0,.57,(240,240,242),1,cv.LINE_AA)
        r=out['views'][n]
        ok=not bool(r['checks'])
        cv.putText(panel,f"{r['common']}/{r['eligible']}"+('' if ok else '  !'),(180,344),0,.5,(99,236,179) if ok else (78,84,255),1,cv.LINE_AA)
        return panel
    for g in out['groups']:
        names=[n for n in obs if n[:3]==g]
        with cf.ThreadPoolExecutor(max_workers=a.workers) as pool:thumbs=list(pool.map(make,names))
        for j in range(0,len(thumbs),20):
            arr=thumbs[j:j+20]
            while len(arr)%5:arr.append(np.zeros_like(arr[0]))
            full=np.vstack([np.hstack(arr[i:i+5]) for i in range(0,len(arr),5)])
            cv.imencode('.jpg',full,[1,93])[1].tofile(review/(f'{g}_{j//20+1:02d}.jpg'))
def choose_samples(obs,paired,dual):
    sc={}
    for n,q in paired.items():
        good=np.flatnonzero(q['good'])
        if len(good)<15:continue
        p=obs[n]['photo'][q['idx'][good]]
        yy=abs(q['ea'][good]-q['eb'][good]) if dual else abs(q['ea'][good])
        # Nearby samples along the photo edge only. Suppress isolated mismatches.
        distances=np.linalg.norm(p[:,None,:]-p[None,:,:],axis=2)
        mask=distances<47.
        counts=mask.sum(1);scores=(mask*np.minimum(yy[None,:],8.)).sum(1)/np.maximum(counts,1)
        scores[counts<8]=0.
        best=int(np.argmax(scores))
        sc[n]=dict(score=float(scores[best]),point=p[best],sel=good[mask[best]])
    chosen=[]
    for g in sorted({k[:3] for k in sc}):
        chosen.append(max((n for n in sc if n[:3]==g),key=lambda n:sc[n]['score']))
    for n in sorted(sc,key=lambda n:-sc[n]['score']):
        if len(chosen)>=3:break
        if n not in chosen and all(k[:3]!=n[:3] or abs(int(k[-4:])-int(n[-4:]))>=4 for k in chosen):chosen.append(n)
    for n in sorted(sc,key=lambda n:-sc[n]['score']):
        if len(chosen)>=3:break
        if n not in chosen:chosen.append(n)
    return [(n,sc[n]) for n in chosen[:3]]
def graphic(a,out,obs,paired):
    import panels
    txt=panels.txt;line=panels.line
    paper=panels.PAPER;ink=panels.INK;teal=panels.TEAL;mute=panels.MUTED
    w,h=1960,1580;dual=bool(a.b)
    page=Image.new('RGB',(w,h),paper);draw=ImageDraw.Draw(page)
    txt(draw,48,24,'河妖后壳     /     固定实拍轮廓     /     '+('流程核验' if a.test else '多高度核对'),23,teal,True)
    txt(draw,w-48,24,'相机 '+out['cameras_sha256'][:10]+'     ∙     观测 '+out['frozen_sha256'][:10],22,mute,False,'ra')
    txt(draw,48,71,'两版外形与实拍边界的同点对照' if dual else '实拍边界与壳体外形',43,ink,True)
    summary=out['all']
    txt(draw,48,142,f"{out['n_views']} 张照片    /    固定观测 {summary['eligible']:,} 点    /    正常命中 {summary['common']:,} 点    /    误差单位为原片像素",24,mute)
    line(draw,48,194,w-48,ink,3)
    samples=choose_samples(obs,paired,dual)
    txt(draw,48,216,'取景位置',24,teal,True)
    txt(draw,392,216,'原图局部',24,teal,True)
    txt(draw,783,216,'A    /    '+out['a'],24,teal,True)
    txt(draw,1174,216,'B    /    '+out['b'] if dual else '实拍边界点',24,teal,True)
    txt(draw,1570,216,'局部绝对偏差',24,teal,True)
    for i,(n,detail) in enumerate(samples):
        y=264+i*357
        o=obs[n];q=paired[n]
        thumb,pt=small_view(a,n,o)
        img=image(a.source,n)
        cen=detail['point'];mag=3.4
        dim=np.array([372,320]);offset=dim*.5-mag*cen
        m=np.array([[mag,0,offset[0]],[0,mag,offset[1]]])
        z=cv.warpAffine(img,m,tuple(dim.astype(int)),flags=cv.INTER_CUBIC)
        corner=np.rint(pt(cen-dim*.5/mag)).astype(int);end=np.rint(pt(cen+dim*.5/mag)).astype(int)
        cv.rectangle(thumb,tuple(corner),tuple(end),(40,40,40),5,cv.LINE_AA)
        cv.rectangle(thumb,tuple(corner),tuple(end),(22,189,255),3,cv.LINE_AA)
        page.paste(Image.fromarray(thumb[:,:,::-1]),(48,y))
        page.paste(Image.fromarray(z[:,:,::-1]),(392,y))
        p=o['photo'][q['idx']];u=o['normal'][q['idx']]
        for col,(key,clr) in enumerate([('ea',(255,226,0)),('eb',(246,83,205))]):
            im=z.copy();p2=p*mag+offset
            if dual or col==0:
                points=(p-u*q[key][:,None])*mag+offset
                for j in range(len(points)):
                    prev=j-1
                    if not (q['good'][j] and q['good'][prev]):continue
                    if np.linalg.norm(points[j]-points[prev])>34:continue
                    if min(np.linalg.norm(points[j]-dim*.5),np.linalg.norm(points[prev]-dim*.5))>310:continue
                    pa,pb=tuple(np.rint(points[j]).astype(int)),tuple(np.rint(points[prev]).astype(int))
                    cv.line(im,pa,pb,(34,39,17),5,cv.LINE_AA)
                    cv.line(im,pa,pb,clr,2,cv.LINE_AA)
            for hit in np.rint(p2[q['good']]).astype(int):
                cv.circle(im,tuple(hit),5,(32,54,34),-1,cv.LINE_AA)
                cv.circle(im,tuple(hit),3,(8,185,255),-1,cv.LINE_AA)
            page.paste(Image.fromarray(im[:,:,::-1]),(783+col*391,y))
        x=1570
        txt(draw,x,y+7,n,29,ink,True)
        txt(draw,x,y+63,f"窗口半径 47 px    /    {len(detail['sel'])} 点",20,mute)
        line(draw,x,y+108,w-48)
        for j,k in enumerate(('ea','eb') if dual else ('ea',)):
            err=abs(q[k][detail['sel']])
            txt(draw,x,y+126+j*56,f"{'AB'[j]}   中位 {np.median(err):.2f}    P95 {p95(err):.2f}",22,ink,True)
        txt(draw,x,y+264,f"中心  ({cen[0]:.0f}, {cen[1]:.0f})",20,mute)
    line(draw,48,1350,w-48,teal,2)
    s=summary['a'];t=summary.get('b')
    text=f"全组 A    中位 {ff(s['median_px'])} px    /    P95 {ff(s['p95_px'])} px"
    if t:text+=f"             B    中位 {ff(t['median_px'])} px    /    P95 {ff(t['p95_px'])} px"
    txt(draw,48,1374,text,26,ink,True)
    txt(draw,48,1433,'橙点为固定照片边缘。青线为 A 投影，紫线为 B 投影。每组优先展示两版差异较大的局部，不代表全组平均水平。' if dual else '橙点为固定照片边缘，青线为模型投影。每组优先展示偏差较大的局部，不代表全组平均水平。',23,ink)
    txt(draw,48,1486,'排除五金、转台支撑和不确定边缘。逐帧缩略图请见 review 目录，绿色为采用点，橙色为剔除点。像面误差无法替代实体试装。',22,mute)
    page.save(a.out/'comparison.png')
def main(a):
    out,obs,paired,d=run(a)
    process(a,out,obs,paired,d)
    graphic(a,out,obs,paired)
    review(a,out,obs)
    report(a,out)
    print(judge(out),flush=True)
if __name__=='__main__':main(parse())
