"""Short path secondary rays in camera space. Accumulation is at display resolution;
the final primary geometry remains antialiased at full resolution."""
import numpy as np,cv2 as cv
F=np.float32
def dot(a,b):return np.sum(a*b,axis=-1)
def normalize(a):return a/np.maximum(1e-10,np.sqrt(dot(a,a))[:,None])
def smooth(geom,field,visible,unit):
    geom=geom.copy();geom[~visible]=[0.,0.,0.,1.e6]
    for step in [1,2,3]:
        den=np.ones(visible.shape,F)
        wsum=field.copy()
        for dx,dy in [(step,0),(-step,0),(0,step),(0,-step)]:
            g=np.roll(geom,(dy,dx),axis=(0,1))
            c=np.roll(field,(dy,dx),axis=(0,1))
            dz=np.abs(geom[:,:,3]-g[:,:,3])
            dn=np.sum((geom[:,:,:3]-g[:,:,:3])**2,axis=-1)
            w=.68/(1+35*dn+np.square(dz/(.13+4*unit*step)))
            w/=1.+np.square((c[:,:,0]-field[:,:,0])*(3.1+step))
            w[~visible]=0.
            if dy>0:w[:dy]=0.
            if dy<0:w[dy:]=0.
            if dx>0:w[:,:dx]=0.
            if dx<0:w[:,dx:]=0.
            wsum+=w[:,:,None]*c;den+=w
        field=wsum/den[:,:,None]
    return field
def compute(st,cam,w,h,name,lights,ns=32,cap=940):
    small=min(1.,cap/max(w,h))
    sw=round(w*small);sh=round(h*small)
    B,T,D,loc,width,center=st.compose(cam,w,h)
    y,x=np.mgrid[:sh,:sw].astype(F)
    x=center[0]+(x.ravel()+.5-.5*sw)*(width/sw)
    y=center[1]-(y.ravel()+.5-.5*sh)*(width/sw)
    eye=normalize(np.column_stack((-x,-y,np.full_like(x,D))))
    direction=np.ascontiguousarray(-eye@B.T,F)
    orig=np.empty_like(direction)
    orig[:]=T+D*B[:,2]
    ht=st.scene.run(orig,direction,output=True)
    visible=ht['primID']>=0
    sel=np.flatnonzero(visible)
    f=ht['primID'][sel]
    u=ht['u'][sel,None];v=ht['v'][sel,None]
    idx=st.faceid[f]
    N=normalize(st.n[idx[:,0]]*(1-u-v)+st.n[idx[:,1]]*u+st.n[idx[:,2]]*v)
    p=orig[sel]+direction[sel]*ht['tfar'][sel,None]+.027*N
    tangent=np.column_stack([N[:,1],-N[:,0],np.zeros_like(u)])
    edge=(N[:,2]**2)>.995
    tangent[edge]=np.column_stack([-N[edge,2],np.zeros(edge.sum(),F),N[edge,0]])
    tangent=normalize(tangent);vertical=np.cross(N,tangent)
    # Rotate the equal-area sequence around each local normal.
    rng=np.random.default_rng(20270102)
    q=rng.random(len(sel),F)*np.float32(2*np.pi)
    ru=tangent*np.cos(q)[:,None]+vertical*np.sin(q)[:,None]
    rv=-tangent*np.sin(q)[:,None]+vertical*np.cos(q)[:,None]
    key,fill,rim=[B@v for v in lights]
    occ=np.zeros(len(sel),F);block=np.zeros((len(sel),3),F);tot=np.zeros_like(block)
    for j in range(ns):
        r=np.sqrt((j+.43)/ns)
        theta=j*2.39996322973
        rd=ru*F(r*np.cos(theta))+rv*F(r*np.sin(theta))+N*F(np.sqrt(1.-r*r))
        hit=st.scene.run(p,rd,output=True)
        z=np.maximum(0.,np.minimum(500.,hit['tfar']))
        near=np.exp(-z/19.)
        obstruct=(hit['primID']>=0).astype(F)
        occ+=obstruct*(.25+.75*near)
        k=np.maximum(0.,rd@key);l=np.maximum(0.,rd@fill);r=np.maximum(0.,rd@rim)
        l2=k*k;k=l2*l2*l2
        if name=='badge':k*=l2
        wts=np.column_stack((k,l*l,r*r*r*r))
        block+=wts*(obstruct*(.56+.43*near))[:,None]
        tot+=wts
    A=np.zeros((sw*sh,4),F)
    A[sel,0]=1-occ/ns
    A[sel,1:]=1-block/np.maximum(.06,tot)
    if name in ('badge','lock','tongue'):
        from studio import cone
        # The low strip light close to the part casts a directional, short-range relief shadow.
        points=13 if ns<28 else 19
        cutoff=20. if name=='badge' else 46.
        shad=np.zeros(len(p),F)
        for d in cone(key,points,.178 if name=='badge' else .30):
            beam=np.empty_like(p);beam[:]=d
            hit=st.scene.run(p,beam,output=True)
            shad+=((hit['primID']>=0)&(hit['tfar']<cutoff))
        A[sel,1]=1.-shad*(.94/points)
    G=np.zeros((sw*sh,4),F)
    G[sel,:3]=N;G[sel,3]=ht['tfar'][sel]
    val=smooth(G.reshape(sh,sw,4),A.reshape(sh,sw,4),visible.reshape(sh,sw),width/sw)
    if name in ('badge','lock','tongue'):
        val[:,:,1]=.20*val[:,:,1]+.80*A[:,1].reshape(sh,sw)
    # Extend values by 2 px under the silhouette for subpixel reconstruction.
    avg=cv.blur(val,(5,5))
    n=cv.blur(visible.reshape(sh,sw).astype(F),(5,5))
    val=np.where(visible.reshape(sh,sw,1),val,avg/np.maximum(.001,n[:,:,None]))
    val[n<.001]=[.82,.77,.80,.75]
    return cv.resize(val,(w,h),interpolation=cv.INTER_LINEAR)
def apply(a,lighting,lights,name):
    n=normalize(a[:,:3])
    a[:,3]=lighting[:,0]
    for i,l in enumerate(lights):
        w=[.16 if name=='badge' else .24,.31,.215][i]
        t=n@l
        diffuse=.5*(t+np.sqrt(t*t+w*w))
        a[:,4+i]=diffuse*lighting[:,1+i]
    return a

