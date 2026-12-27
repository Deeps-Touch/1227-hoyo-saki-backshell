from fit_inside import *
from surface import Skin,sph
from scipy.optimize import minimize_scalar
skin=Skin.load('../fine/model.npz')
tg=[
[49,98,282,18,292,62,61,146,169,60],
[392,67,659,41,665,93,396,118,524,58],
[752,47,1018,59,1020,112,753,96,881,56],
[1114,38,1371,68,1372,123,1114,85,1236,55],
[77,292,260,255,268,290,84,334,171,274],
[426,286,628,263,633,302,429,326,526,272],
[782,275,990,271,991,311,782,312,882,272],
[1151,262,1339,288,1336,328,1147,297,1238,272],
[66,500,266,460,275,501,75,536,168,477],
[415,492,634,468,640,508,420,530,524,477],
[775,482,995,483,997,521,774,521,880,477],
[1142,475,1343,485,1337,522,1138,515,1235,478],
[61,693,272,677,281,717,68,736,170,681],
[404,694,647,679,652,722,408,730,525,681],
[765,692,1006,683,1005,725,764,728,881,681],
[1131,689,1350,686,1347,726,1129,727,1237,681]]
observ=fromgrid('tongue',tg)
corners,err=tri(observ)
print('tongue',corners.round(3),'errors',np.median(err,axis=0).round(3))
t,a,r=sph(corners)
print('t a r wall',np.column_stack([t,a,r,skin.radial(t,a)-r]).round(3))
def unit(q):return q/np.linalg.norm(q)
dx=unit(corners[1]+corners[2]-corners[0]-corners[3])
dy=unit(corners[1]-corners[2]+corners[0]-corners[3])
dz=unit(np.cross(dx,dy))
dy=unit(np.cross(dz,dx))
M=np.column_stack([dx,dy,dz]);O=corners[2:4].mean(0)
print('axis',M.round(3),'origin',O.round(3))
print('local',((corners-O)@M).round(3))
print('pad',((np.array(json.load(open('local/interior.json'))['pad_top']['corners_mm'])-O)@M).round(3))
print('rim other',((skin.point(skin.rim(np.array([227,251])),np.array([227,251]))-O)@M).round(3))
# Visible outer boundary on tongue face. Points are measured from the tongue montage.
arc=[
[(74,76),(104,56),(140,39),(179,26),(223,17),(265,16)],
[(435,45),(455,38),(495,28),(545,23),(605,25),(638,33)],
[(783,34),(825,24),(860,21),(904,23),(940,29),(985,43)],
[(1136,28),(1172,23),(1212,23),(1261,30),(1308,38),(1352,57)],
[(111,272),(143,257),(180,249),(215,246),(245,250)],
[(446,272),(482,258),(518,249),(548,247),(589,249),(611,254)],
[(810,261),(851,251),(883,247),(917,246),(952,252),(976,263)],
[(1179,254),(1207,252),(1244,253),(1272,257),(1311,271)],
[(92,475),(124,457),(162,449),(197,446),(229,450),(249,454)],
[(456,469),(486,454),(529,449),(573,451),(611,460)],
[(807,463),(845,452),(881,449),(920,454),(960,465)],
[(1160,466),(1196,455),(1228,452),(1275,458),(1310,470)],
[(93,670),(126,657),(170,651),(209,651),(251,664)],
[(429,678),(470,661),(517,652),(549,651),(588,656),(620,666)],
[(792,673),(831,659),(884,652),(928,655),(974,668)],
[(1155,673),(1207,656),(1250,653),(1291,661),(1329,673)]]
arcs=fromgrid('tongue',arc)
def xyz(u,v,rz):
    return O+np.stack((24.05*u,v,rz),axis=-1)@M.T
def curved(q,u):
    return xyz(u,8.83+(1-u*u)*(q[0]+q[1]*u+q[2]*u*u),q[3]*(1-u*u))
def err_arc(q,arr=arcs):
    X=curved(q,np.linspace(-1,1,91))
    ds=[]
    for name,obs in arr.items():
        uv=project(X,C[name])
        ds.extend(np.interp(obs[:,0],uv[:,0],uv[:,1])-obs[:,1])
    return np.r_[ds,q[1]*3,(q[3]-2.23)*4]
sol=least_squares(err_arc,np.array([6.45,0.,.8,2.23]),loss='soft_l1',f_scale=1.2)
q=sol.x
print('fit arc',q,'residual',np.median(abs(sol.fun)))
u=np.linspace(-1,1,9)
X=curved(q,u)
print('apex samples',((X-O)@M).round(2),X.round(2))
t,a,r=sph(X);print('top wall radial',np.column_stack([t,a,r,skin.radial(t,a)-r]).round(2))
# Determine expected difference between four root samples and local exterior fitted surface.
for dy0 in [0,4,9,14]:
    us=np.linspace(-1,1,5)
    X=xyz(us,np.full(5,dy0),2.23*(1-us*us))
    t,a,r=sph(X)
    print('height',dy0,'wall radial',np.round(skin.radial(t,a)-r,2),'angle',t.round(2))
def overlay(label,Xs):
    m=meta(label)
    w,h=m['sz']
    b=cv.imread(str(D/(label+'.jpg')))
    for i,(n,xy) in enumerate(m['meta']):
        for Xs0,color in zip(Xs,[(255,240,50),(0,180,253),(45,220,75),(30,45,228)]):
            p=project(Xs0,C[n])-xy+[w*(.5+i%4),h*(.5+i//4)]
            cv.polylines(b,[p.round().astype('int32')],False,color,1,cv.LINE_AA)
    cv.imwrite(str(D/(label+'_check.jpg')),b,[1,98])
us=np.linspace(-1.,1.,81)
apex=curved(q,us)
root=xyz(us,np.zeros_like(us),q[3]*(1-us*us))
D_vec=np.asarray(M[:,2])
for section in ['tongue_side','top','tongue']:
    overlay(section,[apex,apex-3.2*D_vec,root,root+3.75*D_vec])
def sample_band():
    m=meta('top')
    w,h=m['sz']
    b=cv.imread(str(D/'top.jpg'),0).astype('float32')
    pairs={}
    for i,(n,xy) in enumerate(m['meta']):
        sample=b[(i//4)*h:(i//4+1)*h,(i%4)*w:(i%4+1)*w]
        g=cv.GaussianBlur(sample,(5,5),.85)
        dp=cv.Sobel(g,cv.CV_32F,0,1,ksize=3)/8.
        measurements=[]
        for p,sense in ((apex,1),(apex-3.2*D_vec,-1)):
            uv=project(p,C[n])-xy+[w/2,h/2]
            pts=[]
            for x0,y0 in uv[9:-9:2]:
                x=int(round(x0));y=int(round(y0))
                z=dp[y-7:y+9,x]*sense
                k=int(np.argmax(z))
                if k<=0 or k>=15 or z[k]<11:continue
                r0,r1,r2=z[k-1:k+2]
                shift=(r2-r0)/(2*max(.1,2*r1-r0-r2))
                pts.append([x,y-7+k+shift])
            measurements.append(np.asarray(pts)+xy-[w/2,h/2])
        pairs[n]=measurements
    return pairs
bands=sample_band()
def fit_outer(v):
    x=curved(v,us)
    edges=[]
    for n,(front,back) in bands.items():
        uv=project(x,C[n])[::-1]
        edges.extend(np.interp(front[:,0],uv[:,0],uv[:,1])-front[:,1])
    return np.r_[edges,(v[3]-2.23)*7,v[1]*2.5,v[2]-.8]
res=least_squares(fit_outer,q,loss='soft_l1',f_scale=.8)
Q=res.x
apex=curved(Q,us)
print('Q from inside',Q,'px median',np.median(abs(res.fun)),len(res.fun))
def fit_back(v):
    x=apex-v[0]*D_vec+v[1]*M[:,1]
    edges=[]
    for n,(front,back) in bands.items():
        uv=project(x,C[n])[::-1]
        edges.extend(np.interp(back[:,0],uv[:,0],uv[:,1])-back[:,1])
    return np.r_[edges,v[1]*4.]
res2=least_squares(fit_back,[3.35,-.2],loss='soft_l1',f_scale=.8)
print('thickness/height',res2.x,'median px',np.median(abs(res2.fun)))
print('Q from inside apex',apex[40])
print('Q vs old',np.median(abs(err_arc(Q))))
# Outermost face and the silhouette visible from inside differ at the rounded lip.
# Preserve both estimates. Their mid-curve is used as the provisional upper profile.
q1=0.5*(q+Q)
us=np.linspace(-1.,1.,81)
apex=curved(q1,us)
root=xyz(us,np.zeros_like(us),q1[3]*(1-us*us))
target_rim=skin.point(skin.rim(np.array([226.,227.,251.,252.])),np.array([226.,227.,251.,252.]))
print('rim local ends',((target_rim-O)@M).round(2))
print('root0',root[40],'top0',apex[40])
def band_dists(q_fit):
    global apex
    apex=curved(q_fit,us)
    rr=least_squares(fit_back,[3.35,-.2],loss='soft_l1',f_scale=.8)
    return rr.x,np.median(abs(rr.fun))
print('back-only bracket',band_dists(q),band_dists(Q),band_dists(q1))
base=skin.point(*sph(root)[:2])
normal=skin.normal(*sph(root)[:2])
t,a,r=sph(root)
print('root vs outer',np.column_stack(((base-root)@D_vec,np.linalg.norm(base-root,axis=-1),t,a))[::20].round(2))
# Choose the thickness per documentation, not the soft upper backing.
thickness=3.5
back=apex-thickness*D_vec
for section in ['tongue_side','top','tongue']:
    overlay(section,[apex,back,root,base])
def arr(X):return np.asarray(X).round(5).tolist()
def short(X):
    return dict(left=arr(X[0]),centre=arr(X[40]),right=arr(X[-1]),nine_samples=arr(X[::10]))
y=apex[40]-root[40]
yr=float(y@M[:,1])
za=np.asarray(q1).copy()
result={
'unit':'mm',
'orientation':'214-218 calibrated turntable. Viewed from outside with the tongue pointing up, x is right, y up, z outwards. axes_as_columns acts on a column vector.',
'origin_chord_between_shoulders':arr(O),'axes_as_columns':arr(M),
'outer_corners_TL_TR_BR_BL_observed':arr(corners[:4]),'outer_face_paper_target':arr(corners[4]),
'front_top_arc':short(apex),'front_root_curve':short(root),'main_skin_at_base':short(base),
'back_top_arc_estimated':short(back),
'width_mm':48.1,'lateral_height_mm':8.83,'centre_height_mm':round(yr,3),
'face_to_main_skin_radial_mm_at_root':arr(skin.radial(t,a)[::10]-r[::10]),
'parametric':{'domain':'u=-1..1, x=24.05u, root y=0, top y=8.83 + (1-u^2)*(a+b*u+c*u^2), z=d*(1-u^2) on the exposed front. World X=origin+axes@local.','abcd':arr(q1)},
'azimuth_t_root_deg':arr(np.column_stack([a,t])[::10]),
'azimuth_t_apex_deg':arr(np.column_stack(sph(apex)[:2][::-1])[::10]),
'wall_estimate_mm':thickness,
'wall_note':'Nominal photo-based construction value. The black layer obscures the exact back face. Do not derive wall thickness by subtracting the black patch centroid.',
'validation':dict(source_views=len(observ),observed_median_px=arr(np.median(err,axis=0)),outside_centre_height_mm=round(8.83+q[0],3),inside_centre_height_mm=round(8.83+Q[0],3),outer_edge_samples=sum(len(v) for v in arcs.values()),inner_edge_samples=sum(len(v[0]) for v in bands.values()),inside_black_transition_fit=[round(float(i),4) for i in res2.x],outside_arc_median_px=float(np.median(abs(sol.fun))),inside_arc_median_px=float(np.median(abs(res.fun))),colour_legend='cyan top, amber back, green root of tongue, red outer shell at root'),
'clicks':{n:arr(x) for n,x in observ.items()}}
(D/'tongue_fit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
