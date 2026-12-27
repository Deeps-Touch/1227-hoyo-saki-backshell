from outside import *
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from functools import lru_cache
get=lru_cache(maxsize=40)(lambda n,s: __import__('outside').get(n,A if s=='A' else B))
# raw grid XY coordinates. From left to right in each cell: twin shaft tips, brass button, base corners at lip
marks={
'A':[
[191,222,349,123,296,184,131,165,337,41], [512,201,732,184,623,211,470,126,758,106],[862,141,1035,221,926,197,866,59,1093,163],
[179,578,316,540,262,565,133,530,314,482], [530,570,698,561,615,572,499,513,721,506],[893,540,1039,577,951,568,895,485,1083,529],
[187,963,324,925,269,947,134,915,315,872],[517,955,705,947,611,954,488,899,728,889],[885,942,1036,961,944,955,886,882,1083,906],
[191,1342,337,1327,279,1334,133,1287,328,1270],[512,1338,713,1336,616,1337,481,1281,740,1280],[875,1334,1041,1341,942,1337,876,1275,1093,1286]
],
'B':[
[163,226,352,157,275,209,108,164,356,74],[486,194,710,210,593,222,459,115,749,130],[859,142,1021,239,916,204,871,61,1082,176],
[168,583,317,551,255,578,129,533,322,492],[513,569,683,578,595,582,494,512,715,522],[892,539,1013,590,933,573,904,481,1061,544],
[162,970,329,941,257,959,117,916,328,882],[502,959,691,961,590,963,481,903,720,906],[881,941,1009,970,927,957,894,883,1057,921],
[165,1346,340,1338,263,1343,118,1292,340,1279],[496,1343,699,1344,591,1343,475,1283,733,1286],[870,1338,1016,1347,921,1343,884,1276,1067,1294]
]}
def solve(s):
    L,target=(A,330) if s=='A' else (B,150)
    raw=np.array(marks[s],float).reshape(-1,5,2)
    keys=[];pts=[]
    for k,m in enumerate(raw):
        n=closest(C,str(214+k//3),target+36*((k%3)-1))
        _,_,cc=get(n,s)
        keys.append(n)
        a=(m-[400*(k%3),400*(k//3)]-.5)*.5+cc-[100,75]
        if s=='B': a=a[[1,0,2,4,3]]
        pts.append(a)
    pts=np.array(pts)
    def err(X):
        return np.stack([project(X,C[n])-m for n,m in zip(keys,pts)])
    start=np.array([L[1],L[0],L.mean(0),L[1],L[0]])
    tri=least_squares(lambda v:err(v.reshape(-1,3)).ravel(),start.ravel(),loss='soft_l1',f_scale=1.1).x.reshape(-1,3)
    err2=np.linalg.norm(err(tri),axis=-1)
    print(s,'tri',tri.round(3),'median px',np.median(err2,axis=0).round(2))
    S=tri[:2].mean(axis=0)
    print('distance from inside screw heads',np.linalg.norm(S-L.mean(axis=0)),'outer pitch',np.linalg.norm(tri[1]-tri[0]))
    nx=tri[1]-tri[0]; nx=nx/np.linalg.norm(nx)
    nz=S-L.mean(axis=0);nz-=nx*(nx@nz);nz/=np.linalg.norm(nz)
    ny=np.cross(nx,nz);ny=ny*np.sign(-ny[2])
    O0=S-5.75*nz
    M0=np.column_stack([nx,ny,nz])
    def pos(v):
        O=v[:3]
        M=Rotation.from_rotvec(v[3:6]).as_matrix()@M0
        p,w,vb,zb,st,br,by=v[6:]
        local=np.array([[-p/2,0,st],[p/2,0,st],[0,by,br],[-w/2,-vb,zb],[w/2,-vb,zb]])
        return O,M,O+local@M.T
    initial=np.r_[O0,[0.,0.,0.],20,25.76,6.33,2.23,5.74,8.12,.36]
    def cost(v):
        return np.r_[(err(pos(v)[2])/np.array([1.2,1.2,1.55,1.75,1.75])[None,:,None]).ravel(),(v[6:]-initial[6:])/[.35,.55,.45,.35,.45,.65,.45]]
    v=least_squares(cost,initial,loss='soft_l1',f_scale=1.2).x
    O,M,T=pos(v)
    print('fitted',v.round(3),'matrix',M.round(4),'internal heads local',((L-O)@M).round(3),'tri local',((tri-O)@M).round(2))
    print('err',np.median(np.linalg.norm(err(T),axis=2),axis=0).round(2))
    return O,M,dict(origin=O.tolist(),xyz_columns=M.tolist(),local_fit=v[6:].tolist(),triangulated=tri.tolist(),independent_median_px=np.median(err2,axis=0).tolist(),inside_heads_local=((L-O)@M).tolist(),frames=keys,clicked_uv=pts.tolist())
if __name__=='__main__':
    data={}
    for s in 'AB':
        O,M,d=solve(s);data[s]=d
    (D/'pose.json').write_text(json.dumps(data,indent=2))
