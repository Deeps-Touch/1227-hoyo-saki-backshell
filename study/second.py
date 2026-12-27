"""Hoyo second-pass, read-only STL and 3MF audit. Generated files stay in study/second/."""
from pathlib import Path
import os,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent; ROOT=HERE.parent
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):os.environ[key]='1'
sys.path[:0]=[str(ROOT/'validation'),str(ROOT/'validation'/'libs'),str(ROOT/'libs'),str(ROOT.parent/'Tavern1227'/'libs')]
import csv,json,time,argparse,hashlib,zipfile,math
import numpy as np
from shapely import Polygon,contains_xy
import trimesh as tm
import igl
from embreex import rtcore_scene,mesh_construction
from check import audit,stl_read,normals_area
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,data):p.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
def csvwrite(p,rows,fields=None):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields or list(rows[0]));w.writeheader();w.writerows(rows)
def stats(v):
    v=np.asarray(v,dtype=float);v=v[np.isfinite(v)]
    if not len(v):return None
    z=np.percentile(v,[0,50,95,99,100])
    return dict(count=len(v),minimum=float(z[0]),p50=float(z[1]),p95=float(z[2]),p99=float(z[3]),maximum=float(z[4]))
def norm(v):return np.linalg.norm(v,axis=-1)
def distance(a,b):return float(norm(a-b))
def source(path):
    p=Path(path)
    if p.is_absolute():return p.resolve()
    return next((q.resolve() for q in (ROOT/p,Path.cwd()/p,HERE/p) if q.is_dir()),(ROOT/p).resolve())
def main_stl(src,name):
    p=src/(name+'.stl')
    if not p.is_file():raise FileNotFoundError(f'Expected {p}. Use the fabrication directory containing print-coordinate STL files.')
    return p
def metadata(src,ref):
    result={'fallback':[]}
    for k in ('settings','datum'):
        p=src/(k+'.json')
        if not p.is_file():
            p=ref/(k+'.json');result['fallback'].append(k)
        result[k]=read(p);result[k+'_sha256']=sha(p)
    return result
def body(src,name):
    p=main_stl(src,name)
    v,f,kind=stl_read(p)
    return (v,f)
def local(D,side):
    mat=np.array(D['datum'][side],float)
    return mat[:3,:3],mat[:3,3]
def frame_compare(ref,cand):
    result={}
    for side in ('A','B'):
        R,P=local(ref,side);S,Q=local(cand,side)
        if max(np.linalg.norm(r.T@r-np.eye(3)) for r in [R,S])>1e-4 or np.linalg.det(R.T@S)<=0:raise ValueError('Unexpected shear or different handedness vs. same reference seat')
        result[side]=dict(center_mm=Q.tolist(),old_center_mm=P.tolist(),shift_mm=distance(P,Q),
            frame_angle_deg=float(np.rad2deg(np.arccos(np.clip((np.trace(R.T@S)-1)/2,-1,1)))))
    span=lambda d:distance(local(d,'A')[1],local(d,'B')[1])
    result.update(old_span_mm=span(ref),span_mm=span(cand),span_delta_mm=span(cand)-span(ref))
    result['fasteners']={k:{'v1':float(ref['settings']['fasteners'][k]),'candidate':float(cand['settings']['fasteners'][k])} for k in ['pitchA','pitchB','diameter','travel']}
    return result
def exact_3mf(src,name,V,F):
    f=src/(name+'.3mf')
    m=dict(exists=f.is_file(),matches=False)
    if not f.exists():return m
    m['sha256']=sha(f)
    try:
        mesh=tm.load_mesh(f,process=False)
        m.update(unit=str(mesh.units),faces=len(mesh.faces),volume_cm3=float(mesh.volume/1000),is_volume=bool(mesh.is_volume))
        if len(mesh.faces)==len(F):
            maxdiff=max(float(np.max(np.abs(V[F[j:j+50000]]-mesh.vertices[mesh.faces[j:j+50000]]))) for j in range(0,len(F),50000))
            m.update(max_vertex_delta_mm=maxdiff,matches=bool(maxdiff<1e-5 and mesh.units in ('millimeter','millimeters','mm') and mesh.is_volume))
    except Exception as e:m['read_error']=type(e).__name__
    return m
def inspect_flags(folder,V,F,meta):
    # The badge is a bounded region in the original drawing; no short chord is discarded.
    R=np.array(meta['datum']['world_to_print_rotation_rows']);c=np.array(meta['datum']['origin_mm'])
    info=read(ROOT/'detail/local/interior.json')['nameplate']
    W=np.array(info['axes_as_columns']);B=np.array(info['mean_of_corners_mm']);s=np.array(info['dimensions_mm'])
    out={}
    for direction in ('inward','outward'):
        with (folder/(direction+'_flags.csv')).open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
        id0=np.array([int(x['face0']) for x in rows],int)
        P=V[F[id0]].mean(1)
        q=(P@R+c-B)@W
        badge=(np.abs(q[:,:2])<s*.5+2).all(axis=1)&(abs(q[:,2])<8.)
        zone=np.full(len(P),'shell','U15');zone[badge]='nameplate'
        for side in ('A','B'):
            A,T=local(meta,side);w=(P-T)@A
            zone[(abs(w[:,0])<18)&(abs(w[:,1])<20)&(abs(w[:,2])<12)]='seat_'+side
        groups={}
        for label in np.unique(zone):
            sel=np.where(zone==label)[0];row=rows[sel[0]]
            groups[str(label)]=dict(flagged_faces=len(sel),minimum_mm=float(row['distance_mm']),face0=int(row['face0']),
                center_mm=P[sel[0]].tolist(),bounds_mm=[P[sel].min(0).tolist(),P[sel].max(0).tolist()])
        for row,z in zip(rows,zone):row['region']=str(z)
        if rows:csvwrite(folder/(direction+'_locations.csv'),rows)
        out[direction]=groups
    return out
def model_check(src,name,mesh,meta,dest,nvents):
    V,F=mesh;folder=dest/name
    z=audit(main_stl(src,name),folder,thickness=True,thin=2.5,gap=.25,limit=12.,save_field=False)
    z['regions']=inspect_flags(folder,V,F,meta)
    z['mf3']=exact_3mf(src,name,V,F)
    z['expected_handles']=nvents+(4 if name=='back' else 0)
    z['handles']=(2-z['euler_characteristic'])/2 if z['single_closed_oriented_shell_check'] else None
    z['topology_ok']=bool(z['handles']==z['expected_handles'] and z['single_closed_oriented_shell_check'])
    f=src/(name+'_audit.json')
    if f.is_file():
        prior=read(f)
        z['fabrication_digest_matches']=bool(prior.get('stl_sha256')==z['sha256'] and (not z['mf3']['exists'] or prior.get('mf3_sha256')==z['mf3']['sha256']))
    return z
def fit_metrics(old,new,rois=None,include_top=False):
    # No affine correction, scale, reflection or ICP. Compare in the two-latch print frame.
    def side(src,dst):
        V,F=src;X,Y=dst
        tree=igl.AABB();tree.init(X,Y)
        cent=V[F].mean(axis=1);area=normals_area(V,F)[1]
        valid=np.ones(len(cent),bool) if rois is None else rois(cent)
        iv=np.flatnonzero(np.ones(len(V),bool) if rois is None else rois(V))
        ic=np.flatnonzero(valid);assert len(ic) and len(iv)
        def calc(Q):
            ds=[];nearest=[]
            for start in range(0,len(Q),75000):
                a,b,c=tree.squared_distance(X,Y,np.ascontiguousarray(Q[start:start+75000]))
                ds.extend([np.sqrt(np.maximum(a.ravel(),0))]);nearest.append(b.ravel())
            return np.concatenate(ds),np.concatenate(nearest)
        dv,iv2=calc(V[iv]);dc,ic2=calc(cent[ic])
        av=area[ic];ii=np.argsort(dc);cdf=np.cumsum(av[ii]);cdf/=cdf[-1]
        agg={k:float(dc[ii[np.searchsorted(cdf,u)]]) for k,u in [('p50',.50),('p95',.95),('p99',.99)]}
        agg['maximum']=float(dc.max())
        for d in (.05,.1,.25,.5,1):agg['area_pct_over_'+str(d)]=float(100*av[dc>d].sum()/av.sum())
        worst=int(np.argmax(dv))
        out=dict(centroid_area_weighted=agg,centroid_count=len(ic),vertex_distances=stats(dv),worst_vertex_xyz_mm=V[iv[worst]].tolist(),nearest_face0=int(iv2[worst]))
        if include_top:
            keep=[]
            for q in ii[::-1]:
                if dc[q]<1e-5 or len(keep)>=15:break
                p=cent[ic[q]]
                if len(keep) and min(distance(np.array(k['xyz_mm']),p) for k in keep)<10.:continue
                keep.append(dict(face0=int(ic[q]),xyz_mm=p.tolist(),other_face0=int(ic2[q]),distance_mm=float(dc[q])))
            out['separated_peaks']=keep
        return out
    z=dict(reference_to_current=side(old,new),current_to_reference=side(new,old))
    z['max_sampled_mm']=max(max(a['vertex_distances']['maximum'],a['centroid_area_weighted']['maximum']) for a in z.values())
    z['worst_p95_mm']=max(z[k]['centroid_area_weighted']['p95'] for k in ('reference_to_current','current_to_reference'))
    return z
def bridge(P):
    # Interior of original mark cutter in the printing frame. A margin excludes the artificial cut end walls.
    sides=[(35,-26,23),(6,-26,23),(-18,-25,22),(-30,-24,20),(-43,-23,11),(-58,-23,4),(-80,-23,0),(-116,-23,-4.5),(-137,-23,-4.5),(-160,-22,-3),(-195,-22,-3)]
    shape=Polygon([(lo,z) for z,lo,hi in sides]+[(hi,z) for z,lo,hi in reversed(sides)])
    shape=shape.buffer(-3.2,quad_segs=7).buffer(3.2,quad_segs=7).buffer(-.65)
    return contains_xy(shape,P[:,1],P[:,2])
def ray_target(V,F):
    S=rtcore_scene.EmbreeScene(); md=mesh_construction.TriangleMesh(S,np.asarray(V,'float32'),np.asarray(F,'int32'))
    return S,md
def raylen(scene,orig,axis):
    rec=scene[0].run(np.ascontiguousarray(orig,'float32'),np.ascontiguousarray(axis,'float32'),output=1)
    dx=rec['tfar'].astype('float64');dx[rec['primID']<0]=np.inf
    return dx
def vent_rays(mesh,meta,tbl):
    R=np.array(meta['datum']['world_to_print_rotation_rows']);O=np.array(meta['datum']['origin_mm'])
    scene=ray_target(*mesh);scale=meta['settings']['hole_scale']
    orig=[];axes=[];ids=[]
    for row in tbl:
        p=np.asarray(row['profile_mm']);base=np.asarray(row['center'])
        d=p@np.array([row['u'],row['v']])*scale
        N=np.asarray(row['n'])@R.T;N/=norm(N)
        pts=(np.vstack([base,base+d*.5,base+d*.9])-O)@R.T
        orig.append(pts+N*9.);axes.append(np.broadcast_to(-N,pts.shape));ids.append(row['id'])
    lengths=raylen(scene,np.vstack(orig),np.vstack(axes))
    blocks=np.split(lengths<17.999,np.cumsum(list(map(len,orig)))[:-1])
    return dict(holes=len(ids),rays=len(lengths),obstructed_rays=int(np.sum(lengths<17.999)),
        obstructed_centers=[int(i) for i,a in zip(ids,blocks) if a[0]],
        obstructed_holes=[dict(id=int(i),blocked=int(a.sum())) for i,a in zip(ids,blocks) if a.any()])
def seat_scene(mesh,H):
    R,T=H;V,F=mesh
    U=(V-T)@R
    sel=(np.max(np.abs(U),axis=1)<39.)
    return ray_target(U,F[sel[F].all(1)])
def grid(lo,hi,step):
    return np.arange(round(lo/step),round(hi/step)+1)*step
def sample_depth(scene,points):
    base=np.c_[points,np.zeros(len(points))];n=np.zeros_like(base);n[:,2]=1
    outer=15.-raylen(scene,base+15*n,-n)
    inner=-15.+raylen(scene,base-15*n,n)
    for a in (outer,inner):a[np.abs(a)>12]=np.nan
    return np.c_[outer,inner]
def lock_checks(mark,solid,back,ref,meta,side):
    A=local(ref,side);B=local(meta,side)
    refSeat=seat_scene(mark,A);S=seat_scene(solid,A);K=seat_scene(back,B);solidLocal=seat_scene(solid,B)
    x,y=np.meshgrid(grid(-12.9,12.9,.1),grid(-6.,16.6,.1));P=np.c_[x.ravel(),y.ravel()]
    m=sample_depth(refSeat,P);u=sample_depth(S,P)
    oldhit=np.isfinite(m).all(1);newhit=np.isfinite(u).all(1);good=oldhit&newhit
    assert good.sum()>1000
    z=dict(sample_count=len(P),common_points=int(good.sum()),coverage_pct=float(good.mean()*100),
           mask_disagreement_pct=float(100*np.mean(oldhit!=newhit)),outer_diff_mm=stats(abs(m[good,0]-u[good,0])),
           inner_diff_mm=stats(abs(m[good,1]-u[good,1])),seat_chord_mm=stats(u[good,0]-u[good,1]))
    slots=[];step=.025
    pitch=meta['settings']['fasteners']['pitch'+side]
    for s in (-1,1):
        x,y=np.meshgrid(grid(-4.,4.,step)+s*pitch*.5,grid(-2.8,2.8,step))
        points=np.c_[x.ravel(),y.ravel()]
        aa=sample_depth(K,points);bb=sample_depth(solidLocal,points)
        hit=(~np.isfinite(aa).any(1))&np.isfinite(bb).all(1)
        if not hit.any():
            slots.append(dict(valid=False));continue
        h=points[hit];center=(h.min(0)+h.max(0))*.5;length,width=np.ptp(h,axis=0)+step
        slots.append(dict(valid=bool(np.all(np.ptp(h,axis=0)<np.array([7.9,5.5]))),center_xy_mm=center.tolist(),
                          length_mm=float(length),width_mm=float(width),n=len(h)))
    z['slot_scan']=slots;z['slot_pitch_mm']=None
    if all(v['valid'] for v in slots):
        z['slot_pitch_mm']=distance(np.array(slots[0]['center_xy_mm']),np.array(slots[1]['center_xy_mm']))
    f=meta['settings']['fasteners']
    z['slots_match_nominal']=bool(z['slot_pitch_mm'] is not None and abs(z['slot_pitch_mm']-pitch)<.08 and
        all(abs(r['width_mm']-f['diameter'])<.08 and abs(r['length_mm']-f['diameter']-f['travel'])<.08
            and norm(np.array(r['center_xy_mm'])-[s*pitch*.5,0])<.08 for r,s in zip(slots,(-1,1))))
    return z
def no_cut_region(meta):
    def test(P):
        keep=np.ones(len(P),bool)
        for side in ('A','B'):
            A,T=local(meta,side);x,y,z=((P-T)@A).T
            f=meta['settings']['fasteners'];d=f['diameter'];t=f['travel']
            keep&=~((abs(abs(x)-f['pitch'+side]*.5)<(d+t)*.5+1.)&(abs(y)<d*.5+1.)&(abs(z)<12.))
        return keep
    return test
def compare_thickness(ref,key,z,out,old_path):
    item=ref/'check'/key/'summary.json'
    prior=read(item) if item.is_file() else None
    refhash=sha(old_path)
    if refhash==z['sha256']:prior=z
    if not prior or prior['sha256']!=refhash or 'ray_scan' not in prior:
        prior=audit(old_path,out/'prior'/key,thickness=True,save_field=False)
    old=prior['ray_scan']['inward'];new=z['ray_scan']['inward']
    q0=old['area_weighted_quantiles_mm'];q1=new['area_weighted_quantiles_mm']
    delta={k:q1[k]-q0[k] for k in ('p01','p50','p95') if k in q0 and k in q1}
    return dict(old_area_coverage=old['area_coverage'],new_area_coverage=new['area_coverage'],
                old_quantiles_mm=q0,quantile_delta_mm=delta,
                short_face_area_delta_mm2=new['flagged_area_mm2']-old['flagged_area_mm2'],
                short_face_count_delta=new['flagged_faces']-old['flagged_faces'],
                near_gap_count_delta=z['ray_scan']['outward']['flagged_faces']-prior['ray_scan']['outward']['flagged_faces'])
def verdict(ref,cur,D):
    reasons=[];pair_checks=[];notes=[]
    frame=D['frame'];m=D['mark']
    if cur['fallback']:reasons.append('缺候选版原始坐标或设置，按旧版推测，须人工复核')
    if abs(frame['span_delta_mm'])>.05:reasons.append('两座中心跨距变化超过 0.05 mm')
    if any(abs(x['v1']-x['candidate'])>1e-5 for x in frame['fasteners'].values()):reasons.append('安装槽参数已变，更换核对尺并复核实扣')
    for side in 'AB':
        s=m['seats'][side];d=frame[side]
        if d['shift_mm']>.05 or d['frame_angle_deg']>.1:reasons.append(f'{side} 座基准位置或姿态变化')
        if s['coverage_pct']<95 or s['mask_disagreement_pct']>1:reasons.append(f'{side} 座实际重叠不足')
        if any(s[x]['p95']>.05 or s[x]['maximum']>.15 for x in ('inner_diff_mm','outer_diff_mm')):reasons.append(f'{side} 座内外表面变化')
        if not s['slots_match_nominal']:pair_checks.append(f'实测 {side} 侧槽与设计值有差异')
    if m['old_mark_vs_new_solid']['max_sampled_mm']>.40 or m['old_mark_vs_new_solid']['worst_p95_mm']>.15:reasons.append('两座连接弧带变化超过筛查线')
    if not m['reference_digest_ok']:reasons.append('旧版试条摘要尚未核实')
    if not D['models']['solid']['topology_ok']:reasons.append('留实整壳拓扑未通过')
    if D['back_vs_solid_except_slots']['max_sampled_mm']>.10:pair_checks.append('开槽壳与留实壳在锁槽以外有超过 0.10 mm 的采样差')
    if cur['fallback']:pair_checks.append('缺少该版配套 datum 或 settings 文件')
    if D['table_fallback']:pair_checks.append('缺候选版孔表，借用旧表仅供排查')
    if D['expected_vents']!=D['baseline_vents']:pair_checks.append('孔数改变，请确认改版意图')
    for key,z in D['models'].items():
        if not z['topology_ok']:pair_checks.append(f'{key} 未通过拓扑或孔数检查')
        if not z['mf3']['matches']:pair_checks.append(f'{key} 的 3MF 缺失或未通过同形核对')
        if not z.get('fabrication_digest_matches',True):pair_checks.append(f'{key} 的文件摘要与现有审计不符')
        if z['vents']['obstructed_rays']:pair_checks.append(f'{key} 有孔口抽查线被遮挡')
        tq=D['delta'][key].get('thickness',{}).get('quantile_delta_mm',{})
        if tq.get('p01',0)<-.1 or tq.get('p50',0)<-.1:
            notes.append(f'{key} 的 1% 分位或中位法向弦长下降超过 0.10 mm，复核减薄及网格。')
        for direction in ('inward','outward'):
            count=z['regions'][direction].get('shell',{}).get('flagged_faces',0)
            if count:notes.append(f'{key} 一般壳面出现 {count} 个'+('短弦面' if direction=='inward' else '近缝面')+'，请复查坐标。')
    if pair_checks:reasons.append('成套版本检查有未决项')
    return dict(old_mark_geometrically_consistent=bool(not reasons),mark_reasons=reasons,package_blockers=pair_checks,
        notes=notes,package_checks_pass=not pair_checks,thresholds_for_digital_screen_only=dict(span_mm=.05,seat_shift_mm=.05,
        rotation_deg=.1,seat_p95_mm=.05,seat_max_mm=.15,bridge_p95_mm=.15,bridge_max_mm=.40,slot_grid_tolerance_mm=.08,
        min_seat_common_percent=95.,max_disagree_percent=1.,outside_slot_max_mm=.10))
def fmt(x,n=3):return '待核' if x is None else f'{float(x):.{n}f}'
def format_dims(a):return ' × '.join(fmt(x,2) for x in a)
def markdown(d):
    name=d['label'];check=d['decision'];a=d['frame'];m=d['mark']
    old=check['old_mark_geometrically_consistent']
    headline='旧版 mark 可继续用于转印初试，装配仍需实物复核。' if old else '先暂停沿用旧版 mark。按新曲面重出试条，核对差异后再试装。'
    if d['rehearsal']:headline='本次以原版文件作流程演练，并未生成或验证新的修订版。'
    lines=[f'# 河妖后壳｜{name} 原厚裸壳检查','',f'**{headline}**','',
        '同一件的 3MF 与 STL 二选一，按 mm、100% 原尺寸导入。back 带四个试配槽，solid 的锁座留实，两者都保留通风孔。若原扣未拆下实测，优先使用已核对的留实试条转印。禁止照纸钻孔，不要把两个整壳当成一套同时生产。',
        '','## 文件与网格','',
        '| 件名 | 原方向 X × Y × Z（mm） | 净体积（cm³） | 连通体 | 贯穿数 | 自交面对 | 3MF 同形 |',
        '|---|---|---:|---:|---:|---:|---|']
    for key,z in d['models'].items():
        lines.append(f"| {key} | {format_dims(z['dimensions_mm'])} | {fmt(z['signed_volume_mm3']/1000,2)} | {z['edge_connected_components']} | {fmt(z['handles'],0)} | {z['cgal_pairs']} | {'是' if z['mf3']['matches'] else '待核'} |")
    lines+=['','贯穿数按闭合单实体的欧拉示性数推算，另用孔表的局部轴向做有限射线检查。净体积不含耗损、支撑和五金。所有出厂尺寸仍需在冷却静置后复测。']
    for key,z in d['models'].items():
        r=z['vents'];lines+=['',f"- {key} 的边界边 {z['boundary_edges']}、非流形边 {z['nonmanifold_edges']}、非流形点 {z['nonmanifold_vertices']}、绕向冲突 {z['winding_conflicts']}、重复或退化面 {z['duplicate_excess_faces']+z['degenerate_faces']}。{r['holes']} 个孔共抽查 {r['rays']:,} 条轴向线，遮挡 {r['obstructed_rays']} 条。"]
    lines+=['','## 与原版的形状对照','',
        '同一打印基准下直接比较，不额外对齐、缩放或镜像。双向采样每个顶点及三角面中心至另一网格最近点的距离。P95 为两个方向按三角形面积加权后取较大值，最大值是采样最大值。它们只描述两个数字件之间的差异。','',
        '| 对照件 | X / Y / Z 尺寸差（mm） | 体积差（cm³） | P95（mm） | 最大采样差（mm） |','|---|---|---:|---:|---:|']
    for key,r in d['delta'].items():
        diff=' / '.join(f'{i:+.3f}' for i in r['extents_delta_mm'])
        lines.append(f"| {key} | {diff} | {round(r['volume_delta_cm3'],3)+0.:+.3f} | {fmt(r['surface']['worst_p95_mm'],4)} | {fmt(r['surface']['max_sampled_mm'],4)} |")
    lines+=['',f"当前 back 与 solid 避开锁槽周边后的最大采样差为 {fmt(d['back_vs_solid_except_slots']['max_sampled_mm'],4)} mm。坐标原点位于两座中心之间，+X 指向 A，+Y 指向铭文，+Z 朝壳口。",'',
        '## 旧版转印条是否适合','',
        '**' + ('在当前数字筛查范围内一致。' if old else '有待复核的变化。')+'** ' + '。'.join(check['mark_reasons']),
        '',f"两座中心直线跨度原版约 {a['old_span_mm']:.3f} mm，当前约 {a['span_mm']:.3f} mm。此值不等于最大外宽或壳面弧长。旧版 mark 与当前 solid 同一弧带的 P95 为 {m['old_mark_vs_new_solid']['worst_p95_mm']:.4f} mm，最大采样差为 {m['old_mark_vs_new_solid']['max_sampled_mm']:.4f} mm。分析剔除试条人为切边旁 0.65 mm 的区域。",'',
        '| 锁座 | 中心移位（mm） | 坐标轴变化 | 外 / 内面最大差（mm） | 槽中心距（mm） | 留实座中位弦长（mm） |',
        '|---|---:|---:|---|---:|---:|']
    for h in 'AB':
        z=m['seats'][h]
        lines.append(f"| {h} | {a[h]['shift_mm']:.4f} | {a[h]['frame_angle_deg']:.3f}° | {z['outer_diff_mm']['maximum']:.4f} / {z['inner_diff_mm']['maximum']:.4f} | {fmt(z['slot_pitch_mm'],2)} | {z['seat_chord_mm']['p50']:.3f} |")
    lines+=['','锁座按 0.1 mm 间距比较内外面，另按 0.025 mm 间距从开槽版测槽。以中心移位或跨度差 0.05 mm、坐标轴变化 0.1°、座面 P95 / 最大差 0.05 / 0.15 mm、连接带 P95 / 最大差 0.15 / 0.40 mm 作为数字复核触发值。全部门槛在质检 JSON 中列出。这些是本次对照所选的筛查线，并非制造公差或装配合格保证。','',
        '## 厚度与细小特征','',
        '| 件名 | 向内有效覆盖面积 | 弦长 P01 / P50 / P95（mm） | 短弦面数 | 其中位于字牌区 | 向外近缝面数 |','|---|---:|---|---:|---:|---:|']
    for key,z in d['models'].items():
        x=z['ray_scan']['inward'];q=x['area_weighted_quantiles_mm']
        lines.append(f"| {key} | {100*x['area_coverage']:.2f}% | {fmt(q.get('p01'))} / {fmt(q.get('p50'))} / {fmt(q.get('p95'))} | {x['flagged_faces']} | {z['regions']['inward'].get('nameplate',{}).get('flagged_faces',0)} | {z['ray_scan']['outward']['flagged_faces']} |")
    lines+=['','沿每个三角面中心法线取第一个有效对面，排除共顶点和明显不相对的命中，范围 12 mm。向内短于 2.5 mm、向外间隙小于 0.25 mm 的面另列。字牌区按标注坐标的包围区域分类，细笔画也会产生短弦。不能把最短笔画当作壳体最小壁厚，也不能据有效抽样排除所有薄边。','']
    for key,z in d['models'].items():
        th=d['delta'][key]['thickness'];q=th['quantile_delta_mm']
        change=' / '.join(f'{q[k]:+.3f}' if k in q else '未覆盖' for k in ('p01','p50','p95'))
        lines+=['',f"**{key}** 相对原版，弦长 P01 / P50 / P95 变化（mm）为 {change}，短弦面总面积变化 {th['short_face_area_delta_mm2']:+.2f} mm²。三角片数量会随重新剖分而变化。",'']
        for region,x in z['regions']['inward'].items():
            region={'nameplate':'字牌附近','seat_A':'A 座附近','seat_B':'B 座附近','shell':'其他壳面'}.get(region,region)
            pos='，'.join(fmt(v,2) for v in x['center_mm'])
            lines.append(f"- {key} {region}最短筛查弦长 {x['minimum_mm']:.3f} mm，原始面号 {x['face0']}，坐标（{pos}）。")
    lines+=['','## 复核与下一步','']
    for z in check['package_blockers']:lines.append('- **暂停打包**　'+z+'。')
    lines.extend('- '+s for s in check['notes'])
    if not check['package_blockers']:lines.append('- 两种文件通过本次数字文件检查，实际贴合、收缩和五金开合仍需复测。')
    lines+=['- 先核对原扣杆径、同侧孔距和两座直线跨度，再用原扣转印，检查自然落位、两侧同时闭合及释放。请勿强拧或整件缩放。','- 每个区域的面号按原 STL 从 0 起计。详细数字和差异坐标见同目录的 second.json。此报告不替代新照片回投、实体测量、强度验证或材料适用性评估。']
    return '\n'.join(lines)+'\n'
def make_archive(out,src,d):
    if not d['decision']['package_checks_pass']:return None
    zipname='演练样本_勿当作新版本.zip' if d['rehearsal'] else 'hoyo-back-refined.zip'
    target=out/zipname
    items={k+e:src/(k+e) for k in ('back','solid') for e in ('.3mf','.stl')}
    for k in ('second.json','原厚裸壳_质检与试条核对.md'):items[k]=out/k
    for k in ('back','solid'):
        for e,tag in (('.stl',d['models'][k]['sha256']),('.3mf',d['models'][k]['mf3']['sha256'])):
            if sha(items[k+e])!=tag:raise ValueError(f'{k+e} changed during validation')
    hashes={name:sha(p) for name,p in items.items()}
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as archive:
        for name,p in items.items():archive.write(p,name)
        archive.writestr('SHA256SUMS.txt',''.join(hashes[k]+'  '+k+'\n' for k in hashes))
    with zipfile.ZipFile(target,'r') as archive:
        assert archive.testzip() is None
        for k,v in hashes.items():
            with archive.open(k) as f:assert hashlib.file_digest(f,'sha256').hexdigest()==v
    (target.with_suffix('.sha256.txt')).write_text(sha(target)+'  '+zipname+'\n',encoding='utf-8')
    return target
def run(ref,src,dest,label,pack):
    old=metadata(ref,ref);cur=metadata(src,ref)
    def table(meta,folder):
        f=Path(meta['settings']['hole_table'])
        return next((u for u in (folder/f,ROOT/f,folder/f.name) if u.is_file()),None)
    oldp=table(old,ref);newp=table(cur,src)
    baseline=read(oldp)
    holes=read(newp or oldp)
    demo=src.samefile(ref) or all(sha(main_stl(src,k))==sha(main_stl(ref,k)) for k in ('back','solid'))
    D=dict(label='v1 同版演练' if demo else label,rehearsal=demo,source=src.name,reference=ref.name,expected_vents=len(holes),
           baseline_vents=len(baseline),table_fallback=not bool(newp),hole_table_sha256=sha(newp or oldp),frame=frame_compare(old,cur),
           metadata=dict(candidate_fallback=cur['fallback'],settings_sha256=cur['settings_sha256'],datum_sha256=cur['datum_sha256']),
           models={},delta={},mark={})
    old_mesh={};new_mesh={}
    for key in ('back','solid'):
        print('Checking',key,flush=True)
        new_mesh[key]=body(src,key)
        old_mesh[key]=new_mesh[key] if src.samefile(ref) else body(ref,key)
        z=model_check(src,key,new_mesh[key],cur,dest,len(holes))
        z['vents']=vent_rays(new_mesh[key],cur,holes)
        D['models'][key]=z
        V,F=old_mesh[key]
        a,b,c=V[F].transpose(1,0,2)
        vol=float(np.sum(a*np.cross(b,c))/6.)
        D['delta'][key]=dict(extents_delta_mm=(np.array(z['dimensions_mm'])-np.ptp(V,axis=0)).tolist(),
            volume_delta_cm3=(z['signed_volume_mm3']-vol)*.001,reference_sha256=sha(main_stl(ref,key)),
            thickness=compare_thickness(ref,key,z,dest,main_stl(ref,key)),
            surface=fit_metrics(old_mesh[key],new_mesh[key],include_top=True))
    print('Checking mark, grooves, mating surfaces',flush=True)
    mark=body(ref,'mark');so=new_mesh['solid'];ba=new_mesh['back']
    tag=sha(main_stl(ref,'mark'));f=ref/'mark_audit.json'
    D['mark']=dict(reference_sha256=tag,reference_digest_ok=bool(f.exists() and read(f)['stl_sha256']==tag),
        old_mark_vs_new_solid=fit_metrics(mark,so,bridge,include_top=True),
        seats={s:lock_checks(mark,so,ba,old,cur,s) for s in ('A','B')})
    D['back_vs_solid_except_slots']=fit_metrics(ba,so,no_cut_region(cur),include_top=True)
    D['decision']=verdict(old,cur,D)
    for key in ('back','solid'):
        if sha(main_stl(src,key))!=D['models'][key]['sha256']:raise ValueError('Source changed while checking')
    save(dest/'second.json',D)
    (dest/'原厚裸壳_质检与试条核对.md').write_text(markdown(D),encoding='utf-8-sig')
    archive=make_archive(dest,src,D) if pack else None
    print('Result',dest,'package',archive,'mark',D['decision']['old_mark_geometrically_consistent'],D['decision']['package_blockers'])
    return D
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('candidate',nargs='?',default=None,help='Fabrication folder with back/solid STL and 3MF files')
    ap.add_argument('--v2',help='Alternate to positional candidate folder')
    ap.add_argument('--v1',default='v1');ap.add_argument('--label',default='v1.6')
    ap.add_argument('--out',default='check_'+time.strftime('%Y%m%d_%H%M%S'),help='New subfolder name below study/second')
    ap.add_argument('--package',action='store_true')
    opt=ap.parse_args()
    root=HERE/'second';dest=root/opt.out
    if Path(opt.out).name!=opt.out or not root.resolve().is_relative_to(HERE) or not dest.resolve().is_relative_to(root.resolve()):raise ValueError('Only new subdirectories under study/second are allowed.')
    dest.mkdir(parents=True,exist_ok=False)
    result=run(source(opt.v1),source(opt.v2 or opt.candidate or opt.v1),dest,opt.label,opt.package)
    if result['decision']['package_blockers']:sys.exit(2)

