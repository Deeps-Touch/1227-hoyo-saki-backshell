"""Package masked turntable photos as a normalized COLMAP pinhole set.
All inputs relative to ../ unless absolute. Drops holdout views from visual hull and RGB seeding.
"""
from pathlib import Path
import os, sys, json, csv, argparse, concurrent.futures as cf
here=Path(__file__).resolve().parent
os.chdir(here)
base=here.parent
sys.path[:0]=[str(base/'code'),str(base/'libs'),str(Path(os.environ.get('TAVERN_ROOT',str(base.parent/'Tavern1227')))/'libs')]
for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS']: os.environ[k]='1'
import cv2 as cv, numpy as np
from scipy.spatial.transform import Rotation
from scipy import ndimage as ndi
from geo import camdata,center
cv.setNumThreads(1)
def dump(path,value): path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def pstr(x): return ' '.join('%.14g'%r for r in x)
def norm(x): return x / np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-9)
def mat(origin,scale):
    M=np.diag([1./scale]*3+[1.])
    M[:3,3]=-origin/scale
    return M
def package(arg):
    C=camdata(base/arg.cameras)
    out=here/arg.data
    imdir=out/'images'; sp=out/'sparse'/'0'
    if imdir.exists() and any(imdir.glob('*.png')): raise RuntimeError('Choose a fresh dataset name. Use --reseed to reuse packed views.')
    imdir.mkdir(exist_ok=True,parents=True);sp.mkdir(exist_ok=True,parents=True)
    origin=np.array(arg.center,float)
    M=mat(origin,arg.scale)
    info=dict(width=arg.size,height=arg.size,world_mm_to_colmap=M.tolist(),colmap_to_world_mm=np.linalg.inv(M).tolist(),source=arg.source,mask=arg.mask,cameras=arg.cameras,views=[])
    views=[]
    for gi,g in enumerate(arg.groups.split(',')):
        keys=sorted(k for k in C if k.startswith(g+'/'))
        assert keys,g
        # Stagger the azimuth of each ring and keep internal test angles interleaved.
        take=min(len(keys),arg.per_ring or len(keys))
        ids=(np.floor(np.arange(take)*len(keys)/take).astype(int)+gi%max(1,len(keys)//take))%len(keys)
        ev={take//2} if take<10 else {int(round((j+.35+.1*(gi%3))*take/arg.hold))%take for j in range(arg.hold)}
        for j,i in enumerate(sorted(ids)):
            k=keys[i]; eval_=j in ev
            if not (base/arg.mask/(k+'.png')).exists():
                if arg.available: continue
                raise FileNotFoundError(f'Missing mask {k}.png')
            views.append((len(views)+1,k,'eval' if eval_ else 'train'))
    def pack(tup):
        i,k,split=tup
        K,d,R,t=C[k]
        mask=cv.imread(str(base/arg.mask/(k+'.png')),0)
        bgr=cv.imread(str(base/arg.source/(k+'.jpg')))
        assert mask.shape==bgr.shape[:2] and np.max(mask)>=128,k
        assert np.linalg.det(R)>0.99999,k
        # Tight square crop in the rectified frame. OpenCV integer centers are converted
        # to COLMAP's half-pixel convention only when writing cameras.txt.
        contour=max(cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0],key=cv.contourArea)
        uv=cv.undistortPoints(contour.astype('float64'),K,d,P=K).reshape(-1,2)
        lo,hi=uv.min(0),uv.max(0)
        w=arg.size
        span=np.max(hi-lo)+1
        s=w/(span*(1+arg.pad*2))
        offset=((w-1)/2-s*(hi+lo)/2)
        k2=K.copy(); k2[:2]*=s; k2[:2,2]+=offset
        # Prefilter at source scale, then map directly into output. Extend hidden RGB
        # across boundary to reduce edge bleed during minification.
        mask=(mask>127).astype('uint8')*255
        if s<.82:
            sig=.38/s
            a=cv.GaussianBlur(mask,(0,0),sig)
            z=cv.GaussianBlur(cv.bitwise_and(bgr,bgr,mask=mask),(0,0),sig)
            # premultiplication avoids bleeding the raw backdrop into the visible shell
            z=cv.divide(z,cv.merge((a,a,a)),scale=255)
            bgr=z
        u,v=cv.initUndistortRectifyMap(K,d,None,k2,(w,w),cv.CV_16SC2)
        rgb=cv.remap(bgr,u,v,cv.INTER_LINEAR)
        # nearest-neighbor masks use dedicated maps; converted linear maps store a subpixel index
        alpha=cv.remap(mask,*cv.convertMaps(u,v,cv.CV_32FC1),cv.INTER_NEAREST)
        # Segment loss uses a binary alpha. Transparent RGB is filled only within a tiny halo.
        rgb[cv.dilate(alpha,np.ones((3,3),'uint8'))==0]=0
        name=split+'_'+k.replace('/','_')+'.png'
        assert cv.imwrite(str(imdir/name),np.dstack((rgb,alpha)),[cv.IMWRITE_PNG_COMPRESSION,2])
        tt=(R@origin+t.ravel())/arg.scale
        quat=np.roll(Rotation.from_matrix(R).as_quat(),1)
        world_p=np.array([origin+[v,0,0] for v in (-60.,0.,60.)])
        src=cv.projectPoints(world_p,R,t,K,d)[0]
        dst=cv.undistortPoints(src,K,d,P=k2).reshape(-1,2)
        xc=((world_p-origin)/arg.scale@R.T+tt)@k2.T
        err=float(np.linalg.norm(dst-xc[:,:2]/xc[:,2:],axis=1).max())
        return dict(id=i,key=k,split=split,file=name,Kcv=k2.tolist(),R=R.tolist(),t=tt.tolist(),q=quat.tolist(),
                    center_mm=center(C[k]).tolist(),fill=float((alpha>0).mean()),source_shape=list(mask.shape),zoom=float(s),map_roundtrip_error=err)
    with cf.ThreadPoolExecutor(arg.workers) as pool:
        for v in pool.map(pack,views):
            info['views'].append(v)
            if v['id']%10==0:print('packed',v['id'],'/',len(views),flush=True)
    with (sp/'cameras.txt').open('w') as c,(sp/'images.txt').open('w') as im:
        for rec in info['views']:
            i=rec['id']; K=np.array(rec['Kcv']); w=arg.size
            print(i,'PINHOLE',w,w,pstr([K[0,0],K[1,1],K[0,2]+.5,K[1,2]+.5]),file=c)
            print(i,pstr(rec['q']),pstr(rec['t']),i,rec['file'],file=im)
            print(file=im)
    (sp/'points3D.txt').write_text('# Initialization points are supplied separately in seeds.ply\n')
    dump(out/'views.json',info)
    print('Views',len(views),'held out',sum(row['split']=='eval' for row in info['views']),'max mapping error',max(row['map_roundtrip_error'] for row in info['views']))
    return info
def prepared(info,out):
    M=np.array(info['world_mm_to_colmap'])
    obs=[]
    for v in info['views']:
        if v['split']!='train':continue
        rgb=cv.imread(str(out/'images'/v['file']),cv.IMREAD_UNCHANGED)
        a=rgb[:,:,3]
        sil=np.zeros_like(a)
        contour=max(cv.findContours(a,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0],key=cv.contourArea)
        cv.drawContours(sil,[contour],0,255,-1)
        P=(np.array(v['Kcv'])@np.c_[v['R'],v['t']]@M).astype('float32')
        obs.append((P,np.array(v['center_mm'],'float32'),rgb,sil))
    return obs
def xy(X,P,w,h):
    z=X@P[2,:3]+P[2,3]
    x=np.rint((X@P[0,:3]+P[0,3])/z).astype('int32')
    y=np.rint((X@P[1,:3]+P[1,3])/z).astype('int32')
    bad=(x<0)|(x>=w)|(y<0)|(y>=h)|(z<=0)
    x[bad]=0;y[bad]=0
    return y,x
def visual_hull(obs,arg):
    # A coarse, temporary, closed envelope is used only for seed generation.
    # Empty silhouette holes are handled later with near-side visibility tests.
    step=arg.grid_mm
    c=np.asarray(arg.center)
    v=np.arange(-158,159,step,dtype='float32')
    z=np.arange(-139,158,step,dtype='float32')
    sh=(len(v),len(v),len(z)); unit=np.array([v[0],v[0],z[0]],dtype='float32')+c
    Y=np.column_stack(np.unravel_index(np.arange(np.prod(sh)),sh)).astype('float32')*step+unit.astype('float32')
    n=len(obs)
    # Early elimination: allow at least one silhouette inconsistency for imperfect masks.
    cap=max(1,int(round(.025*n)))
    mis=np.zeros(len(Y),'uint16'); ids=np.arange(len(Y))
    for j,(P,o,rgb,sil) in enumerate(obs):
        ii=xy(Y[ids],P,*sil.shape[::-1])
        mis[ids]+=(sil[ii]==0)
        if j%4==3 or j==n-1: ids=ids[mis[ids]<=cap]
    occ=(mis<=cap).reshape(sh)
    labels,count=ndi.label(occ)
    assert count>0
    occ=labels==1+np.argmax(np.bincount(labels.ravel())[1:])
    surface=occ & ~ndi.binary_erosion(occ)
    # Smooth normals suppress quantization, reject the spurious cap formed by finite camera elevations.
    sm=ndi.gaussian_filter(occ.astype('float32'),1.65)
    grad=np.array([g[surface] for g in np.gradient(sm)]).T
    normal=-norm(grad)
    X=Y[surface.ravel()]
    radial=norm(X[:,:2]-c[:2])
    good=(normal[:,2]<arg.top_normal)&((normal[:,:2]*radial).sum(1)>-.05)
    X=X[good];normal=normal[good]
    # Center boundary voxels on the estimated envelope; inner proxies only initialize appearance.
    X=X+normal*((sm[surface][good]-.5)*step/.227)[:,None]
    print('hull',np.count_nonzero(occ),'surface',len(X),'extents',X.min(0),X.max(0),flush=True)
    return X,normal
def train_seeds(info,arg):
    out=here/arg.data
    obs=prepared(info,out)
    rng=np.random.default_rng(1227)
    if arg.mesh:
        import trimesh
        mesh=trimesh.load_mesh(base/arg.mesh)
        X,faces=trimesh.sample.sample_surface(mesh,arg.seed_count,seed=1227)
        normal=mesh.face_normals[faces].copy()
        seedsource='mesh '+arg.mesh
    else:
        X,normal=visual_hull(obs,arg)
        seedsource='visual_hull_train_views'
    X=X.astype('float32'); normal=normal.astype('float32')
    fg=np.zeros(len(X),'float32');bg=fg.copy()
    cand=np.zeros((len(X),3,3),'uint8')
    score=np.full((len(X),3),-2,'float32')
    for P,o,rgb,sil in obs:
        y,x=xy(X,P,*sil.shape[::-1])
        cos=(norm(o-X)*normal).sum(1)
        keep=rgb[y,x,3]>0
        visible=(cos>.35)&(sil[y,x]>0)
        fg+=visible&keep; bg+=visible&~keep
        idx=score.argmin(1); j=np.arange(len(idx))
        take=keep&(cos>.08)&(score[j,idx]<cos)
        score[take,idx[take]]=cos[take];cand[take,idx[take]]=rgb[y[take],x[take],2::-1]
    # Avoid seeds on observed through-holes. Occluded far-side openings remain uncertain.
    good=(bg<=np.maximum(1,(fg+bg)*.18))&(score.max(1)>0)
    if arg.mesh: good=bg<=np.maximum(2,(fg+bg)*.4)
    color=cand[np.arange(len(cand)),score.argmax(1)].copy()
    enough=score.min(1)>0
    color[enough]=np.median(cand[enough],axis=1)
    color[score.max(1)<0]=np.median(color[enough],axis=0)
    if not arg.mesh: good &= ~((np.linalg.norm(X[:,:2]-np.array(arg.center[:2]),axis=1)<55)&(X[:,2]<79))
    X=X[good];normal=normal[good];color=color[good]
    if not arg.mesh:
        # Internal proxies have unknown illumination. Use observed colors as initial values.
        X=np.vstack([X,X-normal*arg.wall_mm])
        color=np.vstack([color,color])
    ids=rng.choice(len(X),size=min(len(X),arg.seed_count),replace=False)
    X=X[ids];color=color[ids]
    M=np.array(info['world_mm_to_colmap'])
    Y=X@M[:3,:3].T+M[:3,3]
    with (out/'seeds.ply').open('wb') as f:
        f.write(('ply\nformat binary_little_endian 1.0\nelement vertex %d\nproperty float x\nproperty float y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n'%len(Y)).encode())
        pack=np.empty(len(Y),dtype=[('pos','<f4',3),('rgb','u1',3)])
        pack['pos']=Y;pack['rgb']=color
        pack.tofile(f)
    dump(out/'init.json',dict(mode=seedsource,seeds=len(X),train_views=len(obs),grid_mm=arg.grid_mm,inner_proxy_mm=arg.wall_mm if not arg.mesh else None,extents_mm=[X.min(0).tolist(),X.max(0).tolist()]))
    print('seeds',len(X),'views',len(obs),flush=True)
def main():
    a=argparse.ArgumentParser()
    a.add_argument('--groups',default='214,215,216,217');a.add_argument('--per-ring',type=int,default=25)
    a.add_argument('--hold',type=int,default=3);a.add_argument('--workers',type=int,default=4)
    a.add_argument('--cameras',default='pose/cameras.json');a.add_argument('--source',default='source');a.add_argument('--mask',default='mask')
    a.add_argument('--data',default='pilot');a.add_argument('--size',type=int,default=768);a.add_argument('--pad',type=float,default=.07)
    a.add_argument('--center',type=float,nargs=3,default=[0.,0.,190.]);a.add_argument('--scale',type=float,default=140.)
    a.add_argument('--grid-mm',type=float,default=2.6);a.add_argument('--wall-mm',type=float,default=3.5)
    a.add_argument('--mesh',help='Optional triangular mesh in same millimeter frame as cameras, relative to ../')
    a.add_argument('--top-normal',type=float,default=.36);a.add_argument('--seed-count',type=int,default=44000)
    a.add_argument('--available',action='store_true');a.add_argument('--reseed',action='store_true')
    args=a.parse_args()
    if args.reseed:
        info=json.loads((here/args.data/'views.json').read_text(encoding='utf-8'))
        args.center=np.array(info['colmap_to_world_mm'])[:3,3].tolist()
    else: info=package(args)
    train_seeds(info,args)
if __name__=='__main__':main()


