"""Deterministic CPU studio for the 214 shell. No edits to source geometry.
Embree secondary rays cache soft visibility at crease-aware surface corners.
Geometry in millimetres. No lighting textures, system changes or network calls."""
from pathlib import Path
import os,sys
ROOT=Path(__file__).resolve().parents[1]
for p in [ROOT/'detail',ROOT/'validation'/'libs',ROOT/'libs']:
    if p.exists():sys.path.insert(0,str(p))
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import cv2 as cv,numpy as np,json,math,hashlib,time,argparse
import trimesh as tm
import igl
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
import hardware
cv.setNumThreads(2)
F=np.float32
def log(*a):print(*a,flush=True)
def unit(v):
    a=np.asarray(v,F);return a/np.maximum(np.sqrt((a*a).sum(-1,keepdims=True)),1.e-10)
def dot(a,b):return np.sum(a*b,axis=-1)
def clip(a):return np.clip(a,0.,1.)
def get_rays(n):
    i=np.arange(n,dtype=float)
    z=1.-2.*(i+.5)/n
    t=2*np.pi*(i*.6180339887498949+.15)
    r=np.sqrt(1-z*z)
    return np.c_[np.cos(t)*r,np.sin(t)*r,z].astype(F)
def cone(D,count,spread=.52):
    a=unit(D);right=unit(np.cross(a,[0.,0.,1.]));up=np.cross(right,a)
    k=np.arange(count);theta=k*2.39996322973
    r=spread*np.sqrt((k+.5)/count)
    return unit(a+r[:,None]*(np.cos(theta)[:,None]*right+np.sin(theta)[:,None]*up))
def camera(center,eye,up,wide=0,dist=1100,margin=.87,ground=False,shift=(0.,0.)):
    v=unit(eye);r=unit(np.cross(up,v));u=unit(np.cross(v,r))
    return dict(center=np.array(center,F),axes=np.stack((r,u,v),axis=-1),wide=wide,dist=dist,margin=margin,ground=ground,shift=shift)
def poses():
    o=[-4,1,184]
    pose=hardware.pose('B');x,y,z=pose[:3,:3].T
    cert=json.loads((ROOT/'detail'/'local'/'interior.json').read_text(encoding='utf8'))['nameplate']
    xr,yd,zo=np.array(cert['axes_as_columns']).T
    badge=np.array(cert['mean_of_corners_mm'])+zo*4
    d=json.loads((ROOT/'detail'/'local'/'tongue_fit.json').read_text(encoding='utf8'))
    at=np.array(d['front_root_curve']['centre']);xt,yt,zt=np.array(d['axes_as_columns']).T
    return {
      'inside':camera(o,[.01,.035,1],[-.53,-.85,0],dist=1150,margin=.893,ground=True),
      'outside':camera(o,[1.,-.4,-.5],[-.4,-.8,.15],dist=1060,margin=.87,ground=True),
      'threequarter':camera(o,[1.,-.46,.92],[-.5,-.86,.15],dist=1020,margin=.84,ground=True),
      'badge':camera(badge,-zo+.18*xr-.10*yd,-yd,wide=85,dist=198),
      'tongue':camera(at+yt*4,zt-.34*xt+.63*yt,yt,wide=95,dist=310),
      'lock':camera(pose[:3,3]+y*4,z-.34*x-.27*y,-y,wide=60,dist=222),
      'cover_in':camera(o,[-.08,-.14,1.],[-.53,-.85,0.],dist=1240,margin=.845,ground=True),
      'cover_out':camera(o,[.91,-.56,.73],[-.5,-.86,.16],dist=1160,margin=.828,ground=True),
    }
def corner_normals(v,f,angle):
    cn=igl.per_corner_normals(v.astype('d'),f.astype('int64'),angle)
    cn=np.nan_to_num(cn.astype(F),copy=False)
    code=np.rint((cn+1.)*177.).astype('int64')
    tag=(f.ravel().astype('int64')<<30)+(code[:,0]<<20)+(code[:,1]<<10)+code[:,2]
    _,keep,inds=np.unique(tag,return_index=True,return_inverse=True)
    mesh_vids=f.ravel()[keep];n=unit(cn[keep])
    return mesh_vids,n,inds.reshape(-1,3).astype('i')
class Studio:
    def __init__(self,model,assembly=True,samples=112,cache=None):
        self.model=Path(model)
        start=time.perf_counter()
        body=tm.load(self.model,force='mesh')
        meshes=[body];materials=[0]
        if assembly:
            for side in ['A','B']:
                for name,m in hardware.located(side).items():
                    kind=m.metadata['finish']
                    materials.append({'brass':2,'bronze':3,'dark':4,'steel':5,'brushed':6}.get(kind,1))
                    meshes.append(m)
        a=np.concatenate([np.full(len(m.faces),k,'uint8') for m,k in zip(meshes,materials)])
        combined=tm.util.concatenate(meshes)
        self.face_mats=a
        v=np.ascontiguousarray(combined.vertices,F);f=np.ascontiguousarray(combined.faces,'i')
        self.v=v;self.f=f
        self.scene=EmbreeScene()
        self.geometry=TriangleMesh(self.scene,v,f)
        self.dirs=get_rays(samples)
        digest=hashlib.sha1(v.tobytes()+f.tobytes()).hexdigest()[:14]
        cache=Path(cache or ROOT/'studio'/'cache')
        cache.mkdir(parents=True,exist_ok=True)
        dataset=cache/f'{digest}_{samples}_v4.npz'
        if dataset.exists():
            db=np.load(dataset)
            self.n=db['n'];self.faceid=db['faceid'];self.ambient=db['ambient'];self.vfield=db['vfield']
        else:
            vid,self.n,self.faceid=corner_normals(v,f,38.)
            p=v[vid]+self.n*.063
            log('Secondary rays',len(p),samples)
            self.ambient,self.vfield=self.prepare(p,self.n)
            np.savez(dataset,n=self.n,faceid=self.faceid,ambient=self.ambient,vfield=self.vfield)
        log('Mesh ready',len(f),'faces',len(self.n),'shading points',round(time.perf_counter()-start,2),'s')
    def prepare(self,p,n):
        vfield=np.empty((len(n),len(self.dirs)),dtype='uint8',order='F')
        sumc=np.zeros(len(n),F)
        occ=np.zeros(len(n),F)
        for i,d in enumerate(self.dirs):
            c=np.maximum(0.,n@d)
            sel=np.flatnonzero(c>0.)
            rays=np.empty((len(sel),3),F);rays[:]=d
            hit=self.scene.run(p[sel],rays,output=True)
            t=hit['tfar']
            vis=hit['primID']>=0
            local=np.exp(-np.minimum(abs(t),500.)/21.)
            occ[sel]+=c[sel]*vis*(.36+.64*local)
            sumc+=c
            c[sel]*=1.-vis*(.86+.12*local)
            vfield[:,i]=np.rint(np.clip(c,0,1)*255).astype('uint8')
        return 1.-occ/np.maximum(sumc,1.e-6),np.ascontiguousarray(vfield)
    def light(self,H,name):
        a=self.dirs@H
        key=unit([-.65,.78,.68])
        if name=='badge':key=unit([-.86,.62,.38])
        if name=='tongue':key=unit([-.7,.5,.42])
        fill=unit([.78,.12,.76])
        rim=unit([.44,.80,-.39])
        def lob(v,k):
            power=np.exp(k*((a@v)-1.))
            return power/max(1.,power@np.maximum(a@v,0.))
        lobes=np.stack([lob(key,7.8 if name!='badge' else 15.),lob(fill,4.),lob(rim,8.)],axis=1).astype(F)
        l=np.empty((len(self.ambient),3),F)
        for i in range(0,len(l),65000):
            l[i:i+65000]=self.vfield[i:i+65000].astype(F)@(lobes/255.)
        return np.column_stack([self.n@H,self.ambient,l]).astype(F),key,fill,rim
    def shade(self,a,v,mat,lights,name):
        n=unit(a[:,:3])
        ao=clip(a[:,3]);key,fill,rim=lights
        g1,g2,g3=a[:,4],a[:,5],a[:,6]
        nv=clip(dot(n,v))
        r=2*nv[:,None]*n-v
        fres=(1.-nv)**3
        # Warm key, cool fill, neutral rear strip. Broad satin resin reflection.
        H=.31*(ao**2.05)+.068
        L=.69*g1+.19*g2+.34*g3
        if name=='badge':L=1.14*g1+.16*g2+.08*g3+.10*ao
        refl=(.099*np.exp((r@key-1.)*7.5)+.045*np.exp((r@fill-1.)*9.)+.16*np.exp((r@rim-1.)*14.0))
        refl=(refl+.123*fres)*ao
        color=np.empty((len(a),3),F)
        color[:,0]=.925*(H+L)+refl+.050*(1-ao)
        color[:,1]=.553*(H+L-.014*g1+.049*g2)+refl+.013*(1-ao)
        color[:,2]=.461*(H+L-.029*g1+.084*g2)+refl
        if self.model.stem=='light':color=color[:,[2,1,0]]*np.array([.89,1.13,.84],F)
        metal=mat>0
        if metal.any():
            R=r[metal];A=ao[metal]
            x,y,z=R.T
            shade=.045+.125*clip(y*.65+.5)
            panel=.89*np.exp(-((x+.23)/.49)**4-((y-.83)/.29)**4)
            panel+=.78*np.exp(-((x-.78)/.22)**4-((y-.07)/.78)**4)
            panel+=.81*np.exp(-((x+.89)/.137)**4-((y+.08)/.64)**4)
            panel+=.61*np.exp(-((y+.73)/.12)**2)
            panel+=.29*np.exp(-((.92*x+.39*y+.41)/.17)**4)*clip(z+.2)
            panel+=.26*clip(-.5*x+y+.17)**2
            value=(shade+panel)*(A*.91+.09)+.077*L[metal]
            paint=np.array([[0.,0.,0.],[.92,.969,1.],[1.31,.671,.21],[.35,.143,.049],[.121,.126,.134],[.59,.66,.72],[.83,.875,.90]],F)[mat[metal]]
            color[metal]=value[:,None]*paint+.036*(A**2)[:,None]
        # Soft shoulder for studio highlights.
        color=np.minimum(color,.76)+.235*(1.-np.exp(-np.maximum(0.,color-.76)/.235))
        return clip(color)**(1/2.20)
    def compose(self,cam,w,h):
        H=cam['axes'];T=cam['center'];D=cam['dist']
        local=(self.v-T)@H;xy=local[:,:2]*(D/(D-local[:,2:]))
        if cam['wide']>0:
            width=cam['wide'];center=np.zeros(2,F)
        else:
            low=xy.min(0);high=xy.max(0)
            width=max(high[0]-low[0],(high[1]-low[1])*w/h)/cam['margin']
            center=(low+high)*.5
        center+=np.array(cam['shift'],F)*width
        return H,T,D,local,width,center
    def ground(self,cam,w,h,ns=24):
        H,T,D,loc,width,center=self.compose(cam,w,h)
        if not cam['ground']:return np.zeros((h,w),F)
        gh=min(h,250);gw=round(w/h*gh)
        y,x=np.mgrid[:gh,:gw].astype(F)
        xx=center[0]+(x+.5-.5*gw)*(width/gw)
        yy=center[1]-(y+.5-.5*gh)*(width/gw)
        N=unit([0,.90,.435]);height=float((loc@N).min())-.45
        k=(N[2]*D-height)/(N[2]*D-N[1]*yy)
        xyz=np.stack((xx*k,yy*k,D*(1.-k)),axis=-1).reshape(-1,3)
        origins=np.ascontiguousarray(xyz@H.T+T,F)
        shadow=np.zeros(len(origins),F)
        for d in cone([-.63,1.,.31],ns,.94):
            if N@d<.08:continue
            rd=np.empty_like(origins);rd[:]=H@d
            hit=self.scene.run(origins,rd,output=True)
            shadow+=(hit['primID']>=0)*np.exp(-np.minimum(abs(hit['tfar']),1500.)/117.)
        shadow=(shadow/ns).reshape(gh,gw)
        shadow=cv.GaussianBlur(shadow,(0,0),max(1.1,.025*gh))*.28+cv.GaussianBlur(shadow,(0,0),max(.75,.006*gh))*.28
        return clip(cv.resize(shadow,(w,h),interpolation=cv.INTER_CUBIC))
    def frame(self,cam,w,h,name,aa=2,opaque=True,ground=True,paths=0,cap=900):
        start=time.perf_counter()
        H,T,D,loc,width,center=self.compose(cam,w,h)
        attr,*lights=self.light(H,name)
        if paths:
            import paths as bounce
            field=bounce.compute(self,cam,w,h,name,lights,paths,cap)
        shadow=self.ground(cam,w,h) if ground else np.zeros((h,w),F)
        out=np.empty((h,w,4),'uint8')
        W=w*aa;Hh=h*aa
        chunk=max(1,170000//(W*aa))
        for i in range(0,h,chunk):
            j=min(i+chunk,h)
            y,x=np.mgrid[i*aa:j*aa,:W].astype(F)
            x=center[0]+(x.ravel()+.5-.5*W)*(width/W)
            y=center[1]-(y.ravel()+.5-.5*Hh)*(width/W)
            eye=unit(np.column_stack((-x,-y,np.full_like(x,D))))
            rays=np.ascontiguousarray(-eye@H.T,F)
            origins=np.empty_like(rays)
            origins[:]=T+D*H[:,2]
            hit=self.scene.run(origins,rays,output=True)
            sel=np.flatnonzero(hit['primID']>=0)
            rgba=np.zeros((len(x),4),F)
            if len(sel):
                f=hit['primID'][sel]
                u=hit['u'][sel,None];v=hit['v'][sel,None]
                p=self.faceid[f]
                a=attr[p[:,0]]*(1-u-v)+attr[p[:,1]]*u+attr[p[:,2]]*v
                if paths:
                    values=cv.resize(field[i:j],(W,(j-i)*aa),interpolation=cv.INTER_LINEAR).reshape(-1,4)[sel]
                    a=bounce.apply(a,values,lights,name)
                color=self.shade(a,eye[sel],self.face_mats[f],lights,name)
                rgba[sel,:3]=color;rgba[sel,3]=1.
            rgba=rgba.reshape((j-i)*aa,W,4)
            if aa>1:rgba=cv.resize(rgba,(w,j-i),interpolation=cv.INTER_AREA)
            out[i:j]=np.rint(clip(rgba)*255).astype('uint8')
        if not opaque:
            out[:,:,:3]=np.rint(clip(out[:,:,:3].astype(F)/np.maximum(1.,out[:,:,3:]))*255)
            return out
        return composite(out,shadow)
def backdrop(w,h):
    y,x=np.ogrid[:h,:w];x=x.astype(F)/w;y=y.astype(F)/h
    b=clip(.943-.075*(x-.25)**2-.08*(y-.78)**2-.019*x+.014*y)
    return b[:,:,None]*np.array([.982,.994,1.],F)
def composite(out,shadow=None):
    h,w=out.shape[:2]
    bg=backdrop(w,h)
    if shadow is not None:bg*=1.-shadow[:,:,None]
    noise=np.random.default_rng(1227).normal(0.,.46,(h,w)).astype(F)
    return np.clip(np.rint(out[:,:,:3]+bg*(255.-out[:,:,3:])+noise[:,:,None]),0,255).astype('uint8')
def save(path,a):
    path=Path(path)
    path.parent.mkdir(exist_ok=True,parents=True)
    ok,buf=cv.imencode(path.suffix,cv.cvtColor(a,cv.COLOR_RGBA2BGRA if a.shape[2]==4 else cv.COLOR_RGB2BGR),[cv.IMWRITE_JPEG_QUALITY,97,cv.IMWRITE_PNG_COMPRESSION,3])
    if not ok:raise ValueError(path)
    path.write_bytes(buf.tobytes())
def pair(stage,w,aa=2,paths=24,cap=910,transparent=False):
    """Two views of the same assembly, matched soft backdrop and contact shadow."""
    h=round(w*9/16)
    canvas=np.zeros((h,w,4),F)
    shadows=np.zeros((h,w),F)
    lib=poses()
    for label,centre,offset in [('cover_out',.268,-.004),('cover_in',.742,.0)]:
        ww=round(1.39*h)
        camera=lib[label]
        camera['shift']=(0.,offset)
        if label=='cover_out':camera['margin']=.843
        if label=='cover_in':camera['margin']=.824
        left=round(centre*w-ww/2)
        src=slice(max(0,-left),min(ww,w-left))
        dst=slice(max(0,left),min(w,left+ww))
        # Straight alpha goes back to premultiplied RGB for compositing.
        q=stage.frame(camera,ww,h,label,aa,False,False,paths,cap)[:,src].astype(F)/255.
        q[:,:,:3]*=q[:,:,3:]
        canvas[:,dst]=q+canvas[:,dst]*(1.-q[:,:,3:])
        if not transparent:
            s=stage.ground(camera,ww,h,ns=42)
            t=np.minimum(np.arange(ww),np.arange(ww)[::-1]).astype(F)
            fade=clip(t/(ww*.145));s*=fade[None,:]
            shadows[:,dst]=1.-(1.-shadows[:,dst])*(1.-s[:,src])
    if transparent:
        canvas[:,:,:3]/=np.maximum(1e-6,canvas[:,:,3:])
        return np.rint(clip(canvas)*255).astype('uint8')
    return composite(np.rint(clip(canvas)*255).astype('uint8'),shadows)

def main():
    arg=argparse.ArgumentParser()
    arg.add_argument('--model',type=Path,default=ROOT/'draft'/'features.stl')
    arg.add_argument('--out',type=Path,default=ROOT/'studio'/'preview')
    arg.add_argument('--width',type=int,default=1440)
    arg.add_argument('--samples',type=int,default=80)
    arg.add_argument('--aa',type=int,default=2)
    arg.add_argument('--bare',action='store_true')
    arg.add_argument('--transparent',action='store_true')
    arg.add_argument('--views',nargs='+',default=['cover','inside','outside','badge','tongue','lock','threequarter'])
    arg.add_argument('--paths',type=int,default=32)
    arg.add_argument('--cap',type=int,default=1060)
    args=arg.parse_args()
    stage=Studio(args.model,not args.bare,args.samples)
    cams=poses()
    for name in args.views:
        start=time.perf_counter()
        w=args.width;h=round(w*(.615 if name in ['badge','tongue','lock'] else .81))
        if name=='cover':a=pair(stage,w,args.aa,args.paths,args.cap,args.transparent)
        else:a=stage.frame(cams[name],w,h,name,args.aa,not args.transparent,not args.transparent,args.paths,args.cap)
        save(args.out/(name+'.png'),a)
        log(name,round(time.perf_counter()-start,2),'s')
if __name__=='__main__':main()




