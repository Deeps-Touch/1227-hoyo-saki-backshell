"""Independent checks for v1.8. From Hoyo1227, run python -B balanced/recheck.py."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'study'))
from second import ROOT,read,sha,save,body,metadata,frame_compare,local,exact_3mf,inspect_flags,vent_rays,grid,lock_checks,seat_scene,sample_depth,stats,np,tm
from scipy.spatial import cKDTree
out=ROOT/'balanced'
base=ROOT/'v2'
r=ROOT/'study/refined02'
new=metadata(out,base);ref=metadata(base,base)
cfg=read(ROOT/'final2.json')
assert cfg==ref['settings'] and cfg['panel_reduction_mm']==.35
cfg['panel_reduction_mm']=.2
assert cfg==new['settings']==read(out/'balanced.json')
assert ref['datum']==new['datum']
q=read(out/'light_audit.json');c=q['check']
assert c['single_closed_oriented_shell_check'] and c['cgal_pairs']==0
assert sha(out/'light.stl')==c['sha256']==q['stl_sha256']
mat=body(out,'light')
v,f=mat
stamp=exact_3mf(out,'light',v,f)
assert stamp['matches'] and stamp['sha256']==q['mf3_sha256']
marks=body(base,'mark');solid=body(base,'solid');back=body(base,'back')
frame_delta=frame_compare(ref,new)
for s in ['A','B']:assert frame_delta[s]['shift_mm']==0
flags=inspect_flags(out/'check/light',v,f,new)
holes=vent_rays(mat,new,read(ROOT/cfg['hole_table']))
assert not holes['obstructed_rays'] and holes['holes']==69
assert (2-c['euler_characteristic'])==2*(holes['holes']+4)
locks={}
for s in ['A','B']:
    raw=lock_checks(marks,solid,mat,ref,new,s)
    assert raw['slots_match_nominal']
    x,y=np.meshgrid(grid(-12.9,12.9,.1),grid(-6.,16.6,.1));P=np.c_[x.ravel(),y.ravel()]
    w=sample_depth(seat_scene(mat,local(new,s)),P)
    u=sample_depth(seat_scene(back,local(ref,s)),P)
    common=(np.isfinite(w)&np.isfinite(u)).all(axis=1)
    diff=np.abs(w[common]-u[common])
    inter=q['locks'][s]['static_intersection_mm3']
    assert not any(inter.values())
    locks[s]=dict(pitch_nominal_mm=cfg['fasteners']['pitch'+s],pitch_sampled_mm=raw['slot_pitch_mm'],slots=raw['slot_scan'],slot_grid_mm=.025,
        support_p05_p50_p95_mm=q['locks'][s]['support_mm'],nominal_static_intersection_mm3=inter,
        seat_grid_mm=.1,seat_points=len(P),seat_both_hit=int(common.sum()),seat_mask_mismatch=int((np.isfinite(w)!=np.isfinite(u)).any(axis=1).sum()),
        seat_abs_depth_delta_vs_back_mm=stats(diff))
glb=tm.load_mesh(out/'views/light.glb',process=False)
points=(glb.vertices*1000-[0,0,48])*[-1,-1,1]
d1=cKDTree(v).query(points,workers=2)[0]
d2=cKDTree(points).query(v,workers=2)[0]
glb_stats=dict(triangles=len(glb.faces),max_symmetric_nearest_vertex_delta_mm=float(max(d1.max(),d2.max())),sha256=sha(out/'views/light.glb'))
print('glb',glb_stats)
assert glb_stats['triangles']==len(f) and glb_stats['max_symmetric_nearest_vertex_delta_mm']<1e-3
weights=[]
for tag,p,h in [('reference',base/'back',0.),('balanced',out/'light',.20),('light',base/'light',.35)]:
    check=read(p.with_name(p.name+'_audit.json'))
    assert sha(p.with_suffix('.stl'))==check['stl_sha256'] and check['extents']==q['extents']
    volume=check['volume_cm3'];t0=weights[0]['volume_cm3'] if weights else volume
    weights.append(dict(type=tag,reduction_mm=h,panel_mm=3.5-h,volume_cm3=volume,saved_cm3=t0-volume,saved_pct=100*(t0-volume)/t0))
src=read(r/'inputs.json')
assert all(sha(ROOT/k)==v for k,v in src['inputs'].items())
sim=[]
for x in read(r/'runs.json'):
    if x['folder'] not in ['mesh_3.2_both_k1','mesh_5.2_both_tongue_k1','mesh_5.2_both_k1']:continue
    for row in x['summary']:
        if row['light_mm'] not in (0,.20,.35):continue
        cases=[v for v in x['comparisons'] if v['light_mm']==row['light_mm']]
        assert len(cases)==6
        entry={k:row[k] for k in ['pitch_mm','support','light_mm','mass_saving_pct','min_nodal_thickness_mm','mean_load_defl_increase_pct','max_load_defl_increase_pct','max_peak_disp_increase_pct','worst_case']}
        entry['case_load_displacement_change_pct']={z['case']:z['change_at_load_pct'] for z in cases}
        sim.append(entry)
assert len(sim)==9
qc=dict(version='v1.8',name='均衡减薄壳',configuration_delta=dict(panel_reduction_mm=.20),datum_identical=True,stl_3mf_match=stamp,stl_sha256=c['sha256'],glb=glb_stats,
    geometry={k:c[k] for k in ['dimensions_mm','vertices','faces','cgal_pairs','boundary_edges','nonmanifold_edges','nonmanifold_vertices','winding_conflicts','degenerate_faces','duplicate_excess_faces','edge_connected_components','euler_characteristic','single_closed_oriented_shell_check']},
    ray_scan=c['ray_scan'],flagged_regions=flags,vents=holes,locks=locks,actual_mesh_volumes=weights,sim_input_hashes_verified=True,
    simulation=sim,limits='网格几何与仿真仅用于尺寸复核和相对选型。材料、打印、装配、承载及疲劳性能未实测。')
qc['flagged_vs_original']={}
for direction in ['inward','outward']:
    read_flags=lambda p:np.loadtxt(p/(direction+'_flags.csv'),delimiter=',',skiprows=1)
    a,b=read_flags(base/'check/back'),read_flags(out/'check/light')
    d,i=cKDTree(a[:,6:9]).query(b[:,6:9])
    assert len(a)==len(b)==len(np.unique(i)) and np.max(d)==0
    qc['flagged_vs_original'][direction]=dict(matched=len(b),max_center_shift_mm=float(d.max()),max_chord_delta_mm=float(np.max(np.abs(a[i,4]-b[:,4]))))
save(out/'summary.json',qc)
print('vents',holes)
for k,d in flags.items():print(k,{r:(g['flagged_faces'],g['minimum_mm']) for r,g in d.items()})
for k,d in locks.items():print(k,d['pitch_sampled_mm'],[(g['length_mm'],g['width_mm']) for g in d['slots']],d['seat_mask_mismatch'],d['seat_abs_depth_delta_vs_back_mm'])
print(weights)
