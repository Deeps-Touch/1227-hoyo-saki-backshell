"""Small displacement shell comparison for the Hoyo project. Units mm. Screening only."""
import os,sys,json,time,csv,argparse,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('HOYO_ROOT',str(HERE.parent)))
os.chdir(ROOT)
sys.path[:0]=[str(ROOT/'code'),str(ROOT/'libs'),str(ROOT.parent/'Tavern1227'/'libs')]
sys.dont_write_bytecode=True
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
from fittings import *
import scipy.sparse as sp
from scipy.sparse.linalg import splu
from scipy.spatial import Delaunay,cKDTree
from shapely import contains_xy
from shapely.geometry import Polygon
cv.setNumThreads(1)
def dot(x,y):return np.einsum('...i,...i->...',x,y)
def norm(x):return np.linalg.norm(x,axis=-1)
def unit(x):return x/np.maximum(1.e-16,norm(x))[...,None]
def save(path,x):Path(path).write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8')
def table(path,rows):
    with Path(path).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def hashfile(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def ring_sample(x,spacing):
    xp=np.vstack((x,x[0]))
    arc=np.r_[0,np.cumsum(norm(np.diff(xp,axis=0)))]
    t=np.linspace(0,arc[-1],max(12,round(arc[-1]/spacing)),endpoint=False)
    return np.column_stack([np.interp(t,arc,col) for col in xp.T])
def cut_loops(g,hpath,hole_scale=1.):
    # Intersect each straight cutter boundary with the actual curved outer surface.
    rows=json.load(open(hpath))
    c=np.array([i['center'] for i in rows])
    n=np.array([i['n'] for i in rows]); u=np.array([i['u'] for i in rows]);v=np.array([i['v'] for i in rows])
    profile=np.array([i['profile_mm'] for i in rows])*hole_scale;nh,npts,_=profile.shape
    V=(c[:,None,:]+profile@np.stack((u,v),axis=1)).reshape(-1,3)
    N=np.repeat(n,npts,axis=0)
    R=V.copy()
    for _ in range(5):
        t,a,_=sph(R);X=g.point(t,a);G=g.normal(t,a)
        R+=N*(dot(X-R,G)/dot(N,G))[:,None]
    residual=norm(g.point(*sph(R)[:2])-R)
    assert residual.max()<.005 and norm(R-V).max()<9.
    return chart(R).reshape(nh,npts,2),[r['id'] for r in rows],c,float(residual.max())
def edges(F):
    a=F.ravel(); b=np.roll(F,-1,axis=1).ravel()
    k=np.minimum(a,b).astype('int64')*(int(F.max())+1)+np.maximum(a,b)
    q=np.argsort(k,kind='stable')
    p=np.r_[0,np.flatnonzero(np.diff(k[q]))+1,len(q)]
    assert np.max(np.diff(p))==2
    border=q[p[:-1][np.diff(p)==1]]
    z=p[:-1][np.diff(p)==2]
    i=q[z];j=q[z+1];assert np.all(a[i]==b[j]) and np.all(a[j]==b[i])
    opp=np.roll(F,1,axis=1).ravel()
    return np.c_[a[border],b[border]],np.c_[a[i],b[i],opp[i],opp[j]],i//3,j//3,len(p)-1
def geometric_grid(g,loops,pitch,nominal=3.5):
    a=np.arange(0,360,.125)
    border=chart(g.point(g.rim(a),a))
    nominal_boundary=Polygon(border,loops)
    assert nominal_boundary.is_valid
    P=ring_sample(border,pitch*.56)
    rings=[ring_sample(z,min(2.25,pitch*.44)) for z in loops]
    shp=Polygon(P,rings)
    assert shp.is_valid
    # Triangular lattice in an azimuthal chart. The final stiffness always uses XYZ, never chart distances.
    X,Y=np.meshgrid(np.arange(-280,281,pitch),np.arange(-280,281,pitch*np.sqrt(3)/2))
    X[1::2]+=pitch*.5
    uv=np.stack([X.ravel(),Y.ravel()],axis=1)
    uv=uv[contains_xy(shp,uv[:,0],uv[:,1])]
    locked=np.vstack([P]+rings)
    d=cKDTree(locked).query(uv)[0]
    uv=np.vstack((locked,uv[d>pitch*.62]))
    tri=Delaunay(uv).simplices.astype('int64')
    cent=uv[tri].mean(axis=1)
    F=tri[contains_xy(shp,cent[:,0],cent[:,1])]
    E,H,i,j,ne=edges(F)
    assert len(np.unique(F))==len(uv)
    expected=[];off=0
    for ring in [P]+rings:
        ids=np.arange(len(ring))+off
        expected.extend(tuple(sorted(val)) for val in np.c_[ids,np.roll(ids,-1)])
        off+=len(ring)
    err=set(map(tuple,np.sort(E,axis=1))).symmetric_difference(expected)
    if err: raise ValueError(('Lost contour segments',len(err),list(err)[:8]))
    t,a=back(uv)
    X=g.point(t,a);N=g.normal(t,a)
    # Keep a common reference surface through the middle of a 3.5 mm nominal skin.
    mid=X-(nominal*.5)*N
    orient=dot(np.cross(mid[F[:,1]]-mid[F[:,0]],mid[F[:,2]]-mid[F[:,0]]),N[F].mean(1))
    if np.median(orient)<0:F=F[:,::-1].copy();orient*=-1
    assert np.min(orient)>0,(np.min(orient),np.sum(orient<=0))
    E,H,i,j,ne=edges(F)
    assert len(uv)-ne+len(F)==1-len(loops)
    h_area=sum(Polygon(z).area for z in loops)
    h_area2=sum(Polygon(z).area for z in rings)
    stats=dict(vertices=len(X),faces=len(F),hinges=len(H),hole_loops=len(rings),boundary_loops=1+len(rings),
               perimeter_exact_edges=len(E),projected_hole_area_error_pct=100*(h_area2/h_area-1),
               max_hole_chart_deviation_mm=max(Polygon(z).hausdorff_distance(Polygon(zz)) for z,zz in zip(loops,rings)),
               chart_pitch_mm=pitch,max_panel_edge_mm=float(norm(mid[F[:,1]]-mid[F[:,0]]).max()))
    return X,N,mid,F,uv,E,H,i,j,stats
def shell_volume(X,N,t,F,E):
    # Close the paired surfaces at every boundary, including all vents, before signed-volume integration.
    I=X-N*t[:,None];x=np.vstack([X,I]);x-=x.mean(0)
    n=len(X);i,j=E.T
    faces=np.vstack([F,F[:,::-1]+n,np.c_[j,i,i+n],np.c_[j,i+n,j+n]])
    a,b,c=x[faces].transpose(1,0,2)
    v=dot(a,np.cross(b,c)).sum()/6.
    assert v>0
    return float(v)
def operators(V,F,H,L,R,nu):
    p,q,r=V[F].transpose(1,0,2)
    cross=np.cross(q-p,r-p);n=unit(cross);area=norm(cross)*.5
    e1=unit(q-p);e2=np.cross(n,e1)
    grad=np.cross(n[:,None,:],np.stack((r-q,p-r,q-p),axis=1))/(2*area[:,None,None])
    gx=dot(grad,e1[:,None,:]);gy=dot(grad,e2[:,None,:])
    x=e1[:,None,:];y=e2[:,None,:]
    B=np.stack((gx[:,:,None]*x,gy[:,:,None]*y,gx[:,:,None]*y+gy[:,:,None]*x),axis=1).reshape((-1,3,9))
    D=np.array([[1.,nu,0.],[nu,1.,0.],[0.,0.,(1.-nu)*.5]])/(1.-nu*nu)
    # Derivative of the signed dihedral rotation. Both normals consistently face outward.
    a,b,c,d=V[H].transpose(1,0,2);ab=b-a;ll=dot(ab,ab)
    s=dot(c-a,ab)/ll;t=dot(d-a,ab)/ll
    w=np.sqrt(ll)*.5
    gc=n[L]*(w/area[L])[:,None];gd=n[R]*(w/area[R])[:,None]
    gb=-s[:,None]*gc-t[:,None]*gd;ga=-(gb+gc+gd)
    G=np.stack([ga,gb,gc,gd],axis=1).reshape((-1,12))
    # l^2/(A1+A2) normalizes hinge spacing. Equilateral patches reproduce pure cylindrical bending.
    bend=ll/(area[L]+area[R])/(12*(1-nu**2))
    n3=len(V)*3
    def matrix(local,idx,k):
        dof=(idx[:,:,None]*3+np.arange(3)).reshape(len(idx),-1)
        seq=np.repeat(np.arange(len(idx)*k),dof.shape[1])
        return sp.csr_matrix((local.ravel(),(seq,np.repeat(dof,k,axis=0).ravel())),shape=(len(idx)*k,n3))
    # D = C.T C. This stores the area-normalized plane-stress strain operator.
    C=np.linalg.cholesky(D).T
    M=matrix((C@B)*np.sqrt(area[:,None,None]),F,3)
    J=matrix(G*np.sqrt(bend)[:,None],H,1)
    for a in np.eye(3):
        for motion in (np.tile(a,(len(V),1)),np.cross(a,V)):
            assert np.max(np.abs(M@motion.ravel()))<1e-8
            assert np.max(np.abs(J@motion.ravel()))<1e-8
    return M,J,area,n
def support(V,mode='both'):
    fixed=np.zeros(len(V),bool);sizes=[]
    for side in 'AB':
        H=hardware.pose(side);x,y,z=((V-H[:3,3])@H[:3,:3]).T
        # Idealized no-slip seats. These are area constraints, not modeled bolts.
        hit=(np.abs(x)<12.8)&(y>-5.8)&(y<15.)&(np.abs(z)<10.)
        assert hit.sum()>=5
        fixed|=hit;sizes.append(int(hit.sum()))
    if mode=='both_tongue':
        _,R,T=insert();x,y,z=((V-T)@R).T
        hit=(np.abs(x)<19.)&(y>-12)&(y<1)&(np.abs(z)<12.)
        assert hit.sum()>=4
        fixed|=hit;sizes.append(int(hit.sum()))
    return fixed,sizes
def load_patches(g,V,F,area,fixed,nominal=3.5):
    w=np.bincount(F.ravel(),weights=np.repeat(area/3.,3),minlength=len(V))
    positions=np.array([[0,0],[-140,0],[140,0],[0,-135],[0,135]],float)
    t,a=back(positions);N=g.normal(t,a);P=g.point(t,a)-(nominal*.5)*N
    loads=[];picks=[];facts=[]
    names=['back','side_A','side_B','tongue_side','letter_side']
    for label,p,n in zip(names,P,N):
        d=norm(V-p)
        weights=w*np.maximum(0.,1-(d/18.)**2)**2
        assert not np.any(weights[fixed]>0.) and (weights>0).sum()>=6
        weights/=weights.sum()
        loads.append(-weights[:,None]*n)
        picks.append([p])
        facts.append(dict(name=label,nominal_location=p.tolist(),force_centroid=(weights@V).tolist(),unit_direction=(-n).tolist(),loaded_nodes=int((weights>0).sum())))
    loads.append(.5*(loads[1]+loads[2]));picks.append([P[1],P[2]])
    names.append('squeeze_AB')
    return np.stack(loads,axis=2).reshape(-1,len(loads)),picks,names,facts
if __name__=='__main__' and '--smoke' in sys.argv:
    g=touch_edge(prep(Skin.load('fine/model.npz')))
    loops,*_=cut_loops(g,'vents/A69_cad.json')
    for h in [7.2,5.2,4.]:
        X,N,V,F,uv,E,H,l,r,stats=geometric_grid(g,loops,h)
        print(stats,flush=True)
        A,B,area,n=operators(V,F,H,l,r,.35)
        fixed,sizes=support(V)
        print(sizes,load_patches(g,V,F,area,fixed)[-1][0])
    sys.exit()
def pressure_summary(V,F,n,area,H,L,R,M,J,fixed,loads,t,scale,nu):
    tF=t[F].mean(axis=1)
    hF=(area[L]+area[R])/(area[L]/tF[L]**3 + area[R]/tF[R]**3)
    # Unit modulus normalizes all candidates to the same arbitrary stiffness. Ratios cancel the modulus.
    alpha=np.repeat(tF,3);beta=scale*hF
    K=(M.T@M.multiply(alpha[:,None])+J.T@J.multiply(beta[:,None])).tocsc()
    K=(K+K.T)*.5
    ok=np.repeat(~fixed,3);free=np.flatnonzero(ok)
    fac=splu(K[free][:,free].tocsc(),permc_spec='MMD_AT_PLUS_A',diag_pivot_thresh=0.,options=dict(SymmetricMode=True))
    u=np.zeros_like(loads)
    u[ok]=fac.solve(loads[ok])
    res=K@u-loads
    residual=float(np.linalg.norm(res[ok])/np.linalg.norm(loads[ok]))
    assert residual<5e-6,residual
    balance=float(np.max(np.abs((res*(~ok[:,None])+loads).reshape(len(V),3,-1).sum(axis=0))))
    assert balance<1.e-5,balance
    A=(M@u)**2*alpha[:,None];B=(J@u)**2*beta[:,None]
    membrane=A.reshape(len(F),3,-1).sum(axis=1)
    bending=np.zeros_like(membrane)
    np.add.at(bending,L,.5*B)
    np.add.at(bending,R,.5*B)
    compliance=dot(loads.T,u.T)
    W=membrane+bending
    assert np.max(np.abs(W.sum(0)/compliance-1))<1e-5
    assert np.all(compliance>0)
    return dict(load_disp=compliance,max_disp=np.max(norm(u.reshape(len(V),3,-1).transpose(0,2,1)),axis=0),
                membrane=membrane,bending=bending,W=W,residual=residual,balance=balance,
                bending_pct=100*bending.sum(0)/W.sum(0))
def weak_zones(V,F,area,fixed,centers,ids,forces,names,solve,reference,light):
    q=V[F].mean(1)
    # Pool strain energy over 14 mm neighborhoods, area-normalize over the remaining material.
    kd=cKDTree(q)
    L=kd.sparse_distance_matrix(kd,14.,output_type='coo_matrix').tocsr()
    L.data=(1.-(L.data/14.)**2)**2
    W=solve['W'];smoothed=(L@W)/((L@area)[:,None]+1e-15)
    intensity=smoothed/(W.sum(axis=0)/area.sum())
    away=cKDTree(V[fixed]).query(q)[0]>25.
    rows=[]
    for j,(name,P) in enumerate(zip(names,forces)):
        avail=away&(cKDTree(P).query(q)[0]>33.)
        for rank in range(3):
            where=np.where(avail,intensity[:,j],0).argmax()
            X=q[where];marker=int(np.argmin(norm(centers-X)))
            region=norm(q-X)<14
            rows.append(dict(light_mm=light,case=name,rank=rank+1,x_mm=X[0],y_mm=X[1],z_mm=X[2],
                    nearest_vent_id=ids[marker],distance_to_vent_center_mm=norm(centers[marker]-X),
                    density_vs_shell=intensity[where,j],region_energy_share_pct=100*W[region,j].sum()/W[:,j].sum(),
                    energy_change_vs_baseline_pct=100*(W[region,j].sum()/reference['W'][region,j].sum()-1)))
            avail&=norm(q-X)>32.
    return rows,intensity
def rungrid(g,args,out,pitch,mode,scale,thickness,loops,hids,centers,detail=True):
    start=time.perf_counter()
    name=f'mesh_{pitch:g}_{mode}_k{scale:g}'
    st=out/name;st.mkdir(exist_ok=True)
    X,N,V,F,uv,E,H,L,R,stats=geometric_grid(g,loops,pitch,thickness[0].wall)
    print(name,'nodes',len(V),'tri',len(F),'mesh',round(time.perf_counter()-start,2),flush=True)
    Am,Ab,area,n=operators(V,F,H,L,R,args.nu)
    fixed,sizes=support(V,mode)
    loads,picks,names,loadinfo=load_patches(g,V,F,area,fixed,thickness[0].wall)
    stats.update(support_nodes=sizes,loads=loadinfo,skin_reference_area_mm2=float(area.sum()),mode=mode,hinge_factor=scale)
    rows=[];weak=[];summary=[]
    baseline=None
    for light,th in zip(args.light,thickness):
        t=th(X)
        v=shell_volume(X,N,t,F,E)
        t0=time.perf_counter()
        result=pressure_summary(V,F,n,area,H,L,R,Am,Ab,fixed,loads,t,scale,args.nu)
        if baseline is None:
            baseline=result
            v0=v
            denom=t
        change=100*(result['load_disp']/baseline['load_disp']-1.)
        peak=100*(result['max_disp']/baseline['max_disp']-1.)
        gain=100*(1.-v/v0)
        if detail:
            zones,field=weak_zones(V,F,area,fixed,centers,hids,picks,names,result,baseline,light)
            weak+=zones
            np.savez_compressed(st/f'field_{light:.2f}.npz',V=V,F=F,uv=uv,thickness=t,fixed=fixed,intensity=field,energy=result['W'],load_points=np.asarray([p[0] for p in picks[:5]]),loads=loads)
        sm=dict(pitch_mm=pitch,support=mode,hinge_factor=scale,light_mm=light,volume_cm3=v/1000.,
                relative_same_material_mass_pct=100*v/v0,mass_saving_pct=gain,
                min_nodal_thickness_mm=float(t.min()),max_nodal_thickness_mm=float(t.max()),
                max_load_defl_increase_pct=float(change.max()),worst_case=names[int(change.argmax())],
                mean_load_defl_increase_pct=float(change.mean()),max_peak_disp_increase_pct=float(peak.max()),
                linear_solver_residual=result['residual'],equilibrium_error=result['balance'])
        summary.append(sm)
        for j,key in enumerate(names):
            rows.append(dict(pitch_mm=pitch,support=mode,hinge_factor=scale,light_mm=light,case=key,mass_saving_pct=gain,
                             relative_load_displacement_pct=100+change[j],relative_global_peak_pct=100+peak[j],
                             change_at_load_pct=change[j],change_of_max_pct=peak[j],bending_share_pct=result['bending_pct'][j],
                             normalized_compliance=result['load_disp'][j],normalized_peak=result['max_disp'][j]))
        print('variant',light,round(v*.001,1),'cm3, saving',round(gain,3),'%, deflection changes',change.round(2), 'sec', round(time.perf_counter()-t0,2),flush=True)
    stats.update(seconds=round(time.perf_counter()-start,3))
    save(st/'grid.json',stats)
    if weak:table(st/'hotspots.csv',weak)
    table(st/'comparisons.csv',rows);table(st/'mass_and_flex.csv',summary)
    return dict(folder=name,summary=summary,comparisons=rows,stats=stats)
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--model',default='fine/model.npz')
    a.add_argument('--holes',default=None)
    a.add_argument('--config',help='Optional project JSON with thickness, hole_scale, hole_table')
    a.add_argument('--hole-scale',type=float,default=None)
    a.add_argument('--pitch',nargs='+',type=float,default=[5.2,4.,3.2])
    a.add_argument('--nu',type=float,default=.35)
    a.add_argument('--light',nargs='+',type=float,default=[0.,.2,.35,.5])
    a.add_argument('--out',default='run_'+time.strftime('%Y%m%d_%H%M%S'))
    a.add_argument('--sensitivity',action='store_true')
    a.add_argument('--supports',choices=['both','both_tongue'],default='both')
    args=a.parse_args()
    assert args.light[0]==0 and min(args.light)>=0 and max(args.light)<2 and 0<args.nu<.5
    cfg=json.loads(Path(args.config).read_text(encoding='utf-8-sig')) if args.config else {}
    args.holes=args.holes or cfg.get('hole_table','vents/A69_cad.json')
    if args.hole_scale is None:args.hole_scale=cfg.get('hole_scale',1.)
    args.thickness={k:v for k,v in cfg.get('thickness',{}).items() if k in ['wall','rib','boss','plate']}
    assert args.hole_scale>0 and min(args.thickness.values(),default=1)>0
    out=HERE/args.out
    if not out.resolve().is_relative_to(HERE) or out.exists():raise ValueError('Use a new folder name in study.')
    out.mkdir(parents=True)
    g=touch_edge(prep(Skin.load(args.model)))
    loops,hids,centers,res=cut_loops(g,args.holes,args.hole_scale)
    fields=draw_fields()
    thickness=[ShellWall(g,light=ell,fields=fields,**args.thickness) for ell in args.light]
    meta=dict(options=vars(args),inputs={file:hashfile(file) for file in [args.model,args.holes,'detail/local/pose.json','detail/local/tongue_fit.json','code/fittings.py','code/ribs.py']},
              centers=centers.tolist(),hole_ids=hids,cutter_intersection_residual_mm=res,normalization='E=1, unit force. Interpret case ratios only.')
    if args.config:meta['inputs'][args.config]=hashfile(args.config)
    save(out/'inputs.json',meta)
    cases=[]
    for pitch in args.pitch:
        cases.append(rungrid(g,args,out,pitch,args.supports,1.,thickness,loops,hids,centers,detail=(pitch==min(args.pitch))))
    if args.sensitivity:
        for mode,k in [(args.supports,.65),(args.supports,1.5),('both_tongue' if args.supports=='both' else 'both',1.)]:
            cases.append(rungrid(g,args,out,max(args.pitch),mode,k,thickness,loops,hids,centers,False))
    table(out/'mass_and_flex.csv',[r for x in cases for r in x['summary']])
    table(out/'comparisons.csv',[r for x in cases for r in x['comparisons']])
    save(out/'runs.json',cases)
    print('Complete',out)
if __name__=='__main__':main()

