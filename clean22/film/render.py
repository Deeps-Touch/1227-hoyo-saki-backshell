from prep import *
import gpu as g
from dataclasses import dataclass

def norm(x):
 x=np.asarray(x,dtype=float);return x/np.linalg.norm(x)
R=norm([-.847,.531,0]);V=norm([0,0,1]);U=np.cross(V,R);B=np.column_stack((R,U,V));O=np.array([-4.,1.,178.])
def local(X):
 return (np.asarray(X)-O)@B

@dataclass
class Cam:
 T: np.ndarray
 H: np.ndarray
 width: float
 dist: float
 ground: float=1
 badge: float=0
 def eye(self):
  return self.T+self.dist*self.H[:,2]

def cam(yaw=-49,ph=8,target=(0,0,0),width=667,dist=1150,roll=0,ground=1,badge=0):
 a,e,b=np.radians([yaw,ph,roll])
 r=np.array([np.cos(a),0,-np.sin(a)])
 v=np.array([np.cos(e)*np.sin(a),np.sin(e),np.cos(e)*np.cos(a)])
 u=np.cross(v,r)
 H=B@np.column_stack((r*np.cos(b)+u*np.sin(b),-r*np.sin(b)+u*np.cos(b),v))
 return Cam(O+B@target,H,width,dist,ground,badge)

# Real spherical harmonic basis through degree three. Project only the smooth
# incident field. Sharp features, surface normals and eye vectors stay exact.
def basis(d):
 x,y,z=d.T
 return np.column_stack((np.ones(len(x)),x,y,z,x*y,x*z,y*z,x*x-y*y,3*z*z-1,
  x*(x*x-3*y*y),y*(3*x*x-y*y),x*y*z,(x*x-y*y)*z,x*(5*z*z-1),y*(5*z*z-1),z*(5*z*z-3)))

def coeffs(st):
 Y=basis(st.dirs.astype('d'))
 H=(np.linalg.pinv(Y).T/255.).astype('f')
 a=np.empty((len(st.n),H.shape[1]),'f')
 for k in range(0,len(a),60000):
  a[k:k+60000]=st.vfield[k:k+60000].astype('f')@H
 return Y,a

def denoise(st,co):
 # Smooth light transport only across similarly oriented, similarly occluded
 # surface neighbours. Do not alter vertices, normals, creases or lettering.
 from scipy.sparse import csr_matrix
 start=time.perf_counter()
 i=st.faceid.ravel();j=st.faceid[:,[1,2,0]].ravel()
 n=st.n;p=st.vertices
 diff=p[i]-p[j]
 d2=np.einsum('ij,ij->i',diff,diff)
 w=np.maximum(0,1-np.einsum('ij,ij->i',n[i],n[j]))
 w=np.exp(-76*w-(st.ambient[i]-st.ambient[j])**2/.009-d2/24.)
 w[st.material[i]!=0]=0
 M=csr_matrix((w,(i,j)),shape=(len(n),len(n)),dtype='f')
 M=M+M.T
 rows=np.asarray(M.sum(axis=1)).ravel()
 M.setdiag(rows*.55+1)
 inv=(1./np.asarray(M.sum(axis=1))).astype('f')
 attr=np.column_stack((st.ambient,co))
 q=attr
 for _ in range(8):q=(M@q)*inv
 r=attr*.105+q*.895
 print('smooth',round(time.perf_counter()-start,2),flush=True)
 return r[:,0],r[:,1:]
def uniforms(st,Y,c):
 a=st.dirs@c.H
 k=c.badge
 key=norm(np.array([-.65,.78,.68])+k*np.array([-.21,-.16,-.30]))
 fill=norm([.78,.12,.76]);rim=norm([.44,.8,-.39])
 def lob(v,s):
  q=np.exp(s*((a@v)-1.))
  return q/max(.0001,q@np.maximum(a@v,0.))
 weights=(np.array([lob(key,7.8+7.2*k),lob(fill,4.),lob(rim,8.)])@Y)
 return weights.astype('f'),np.asarray([key,fill,rim],'f')

screenVS="""
out vec2 uv;
void main(){
 vec2 a=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
 uv=a; gl_Position=vec4(a*2.-1.,0.,1.);
}
"""
backFS="""
in vec2 uv;out vec4 frag;
uniform vec4 dims;
uniform vec3 plane;
uniform vec3 contact;
uniform float opacity;
void main(){
 vec2 g=(uv-.5)*dims.xy;
 float q=uv.x-.26, s=uv.y-.22;
 vec3 bg=(.948-.064*q*q-.082*s*s-.020*uv.x+.004*uv.y)*vec3(.982,.994,1.);
 vec3 v=vec3(g,-dims.z);
 float denom=dot(plane,v);
 if(denom<-.0001&&opacity>.0001){
  float t=(dot(plane,contact)-plane.z*dims.z)/denom;
  if(t>0.){
   vec3 p=vec3(g*t,dims.z*(1.-t))-contact;
   float shadow=.235*exp(-dot(p-vec3(14.,0.,-4.),p-vec3(14.,0.,-4.))*.000083);
   shadow+=.174*exp(-dot(p,p)*.00030);
   shadow+=.155*exp(-dot(p,p)*.00135);
   bg*=1.-opacity*shadow;
  }
 }
 frag=vec4(bg,1.);
}
"""
bodyVS="""
layout(location=0)in vec3 pos;
layout(location=1)in vec3 normalIn;
layout(location=2)in float aoIn;
layout(location=3)in float type;
layout(location=4)in vec4 h0;
layout(location=5)in vec4 h1;
layout(location=6)in vec4 h2;
layout(location=7)in vec4 h3;
uniform mat3 H;uniform vec3 T;uniform vec4 dims;
uniform vec4 sh[12];
out vec3 n;out vec3 energy;out vec3 eye;
out float ao;flat out int mat;
float evalSH(int i){return dot(h0,sh[i])+dot(h1,sh[i+1])+dot(h2,sh[i+2])+dot(h3,sh[i+3]);}
void main(){
 vec3 local=H*(pos-T);
 n=H*normalIn;
 ao=aoIn;mat=int(type+.5);
 float d=dims.z-local.z;
 eye=vec3(-local.xy,d);
 energy=clamp(vec3(evalSH(0),evalSH(4),evalSH(8)),0.,1.);
 gl_Position=vec4(local.xy*2.*dims.z/dims.xy,1.00125078*d-4.00250156,d);
}
"""
bodyFS="""
in vec3 n;in vec3 energy;in vec3 eye;
in float ao;flat in int mat;
out vec4 frag;
uniform vec3 lights[3];
uniform float badge;
float pow2(float a){return a*a;}
float pow4(float a){return pow2(pow2(a));}
float sat(float a){return clamp(a,0.,1.);}
void main(){
 vec3 N=normalize(n),V=normalize(eye);
 float nv=sat(dot(N,V));vec3 R=reflect(-V,N);
 float fres=pow(1.-nv,3.);
 vec3 key=lights[0],fill=lights[1],rim=lights[2];
 float H=.31*pow(max(ao,0.),2.05)+.068;
 float L=mix(dot(energy,vec3(.69,.19,.34)),dot(energy,vec3(1.24,.23,.12))+.18*ao,badge);
 float refl=.099*exp((dot(R,key)-1.)*7.5)+.045*exp((dot(R,fill)-1.)*9.)+.16*exp((dot(R,rim)-1.)*14.);
 refl=(refl+.123*fres)*ao;
 float g1=energy.x,g2=energy.y;
 vec3 color=vec3(.925*(H+L),.558*(H+L-.014*g1+.049*g2),.478*(H+L-.029*g1+.084*g2))+vec3(.05,.013,0.)*(1.-ao)+refl;
 if(mat>0){
   float x=R.x,y=R.y,z=R.z;
   float shade=.045+.125*sat(y*.65+.5);
   float panel=.89*exp(-pow4((x+.23)/.49)-pow4((y-.83)/.29))
     +.78*exp(-pow4((x-.78)/.22)-pow4((y-.07)/.78))
     +.81*exp(-pow4((x+.89)/.137)-pow4((y+.08)/.64))
     +.61*exp(-pow2((y+.73)/.12))
     +.29*exp(-pow4((.92*x+.39*y+.41)/.17))*sat(z+.2)
     +.26*pow2(sat(-.5*x+y+.17));
   float value=(shade+panel)*(.55+.45*ao)+.064*L;
   const vec3 paint[7]=vec3[](vec3(0),vec3(.92,.969,1.),vec3(1.31,.671,.21),vec3(.35,.143,.049),vec3(.121,.126,.134),vec3(.59,.66,.72),vec3(.83,.875,.90));
   color=value*paint[mat]+.036*pow2(ao);
 }
 color=min(color,vec3(.76))+.235*(1.-exp(-max(vec3(0.),color-.76)/.235));
 frag=vec4(pow(clamp(color,0.,1.),vec3(.45454545)),1.);
}
"""

packFS="""
layout(binding=0) uniform sampler2D img[4];out vec4 frag;
vec3 lumaTap(ivec2 p){
 return (texelFetch(img[0],p,0).rgb+texelFetch(img[1],p,0).rgb+texelFetch(img[2],p,0).rgb+texelFetch(img[3],p,0).rgb)*.25;
}
vec3 chromaTap(vec2 p){
 return (textureLod(img[0],p,0.).rgb+textureLod(img[1],p,0.).rgb+textureLod(img[2],p,0.).rgb+textureLod(img[3],p,0.).rgb)*.25;
}
uniform vec2 dim;
void main(){
 int width=int(dim.x),height=int(dim.y);
 ivec2 p=ivec2(gl_FragCoord.xy);
 vec4 c;
 if(p.y<height){
  int x=p.x*4;
  vec3 k=vec3(.2126,.7152,.0722)*(219./255.);
  for(int j=0;j<4;j++)c[j]=dot(k,lumaTap(ivec2(x+j,height-1-p.y)))+16./255.;
 }else{
  int f=(p.y-height)*width+p.x*4;
  bool cr=f>=width*height/4;
  f%=width*height/4;
  vec3 k=(cr?vec3(.5,-.45415291,-.04584709):vec3(-.11457211,-.38542789,.5))*(224./255.);
  int x=(f%(width/2))*2,y=height-2-2*(f/(width/2));
  for(int j=0;j<4;j++)c[j]=dot(k,chromaTap(vec2(x+2*j+1,y+1)/dim))+128./255.;
 }
 frag=c.bgra;
}
"""
FRAME=0x8D40;RENDER=0x8D41;COLOR=0x8CE0;DEPTH=0x8D00;TEXTURE=0x0DE1
def fbo(w,h,samples,depth=False):
 target=g.gen(g.GenFramebuffers);g.BindFramebuffer(FRAME,target)
 tex=None
 if samples:
  for channel,fmt in [(COLOR,0x8058),(DEPTH,0x81A6)]:
   rb=g.gen(g.GenRenderbuffers);g.BindRenderbuffer(RENDER,rb);g.RenderbufferStorageMultisample(RENDER,samples,fmt,w,h)
   g.FramebufferRenderbuffer(FRAME,channel,RENDER,rb)
 else:
  tex=g.gen(g.GenTextures);g.BindTexture(TEXTURE,tex)
  g.TexImage2D(TEXTURE,0,0x8058,w,h,0,0x1908,0x1401,None)
  for param in [0x2800,0x2801]:g.TexParameteri(TEXTURE,param,0x2601)
  g.FramebufferTexture2D(FRAME,COLOR,TEXTURE,tex,0)
 if g.CheckFramebufferStatus(FRAME)!=0x8cd5:raise RuntimeError('framebuffer invalid')
 g.checkgl()
 return target,tex

class Rig:
 def __init__(self,st,w=1280,h=720,samples=4):
  self.st=st;self.w=w;self.h=h
  assert w%8==0 and h%2==0
  self.geom=g.compile(bodyVS,bodyFS);self.bg=g.compile(screenVS,backFS);self.pack=g.compile(screenVS,packFS)
  self.bufA,_=fbo(w,h,samples,True)
  self.resolved=[fbo(w,h,0) for _ in range(4)]
  self.bufC,_=fbo(w//4,h+h//2,0)
  self.vao=g.gen(g.GenVertexArrays);g.BindVertexArray(self.vao)
  self.Y,co=coeffs(st)
  from relight import replace_shell
  ambient,co=replace_shell(st,co)
  a=np.ascontiguousarray(np.column_stack([st.vertices,st.n,ambient,st.material,co]),dtype='f')
  t=np.ascontiguousarray(st.faceid,dtype='uint32')
  for kind,data in [(0x8892,a),(0x8893,t)]:
   buf=g.gen(g.GenBuffers);g.BindBuffer(kind,buf);g.BufferData(kind,data.nbytes,data.ctypes.data,0x88E4)
  off=0
  for i,k in enumerate([3,3,1,1,4,4,4,4]):
   g.EnableVertexAttribArray(i);g.VertexAttribPointer(i,k,0x1406,0,a.shape[1]*4,off);off+=k*4
  self.count=t.size;g.Enable(0x809D);g.Disable(0xBD0)
  self.shadow=local(st.vertices)
  bottom=self.shadow[:,1].min()
  self.foot=self.shadow[self.shadow[:,1]<bottom+12].mean(0)
  self.foot[1]=bottom-.8
  self.anchors=O+B@self.foot;self.locs={}
  print('basis bounds',self.shadow.min(0),self.shadow.max(0),'foot',self.foot,flush=True)
  self.yuvbuf=np.empty((h+h//2,w),'u1');self.snap=np.empty((h,w,4),'u1')
  g.checkgl()
 def loc(self,prog,key):
  idx=prog,key
  if idx not in self.locs:self.locs[idx]=g.GetUniformLocation(prog,key.encode())
  return self.locs[idx]
 def vec(self,p,k,v,count):
  a=np.ascontiguousarray(v,'f')
  fn=g.Uniform3fv if count==3 else g.Uniform4fv
  fn(self.loc(p,k),a.size//count,a.ctypes.data)
 def render4(self,cams):
  for i,c in enumerate(cams):
   out=self.draw(c,'temporal',i)
  return out
 def draw(self,c,format='rgb',subframe=0):
  w,h,st=self.w,self.h,self.st
  dims=(c.width,c.width*h/w,c.dist,1.)
  H=np.ascontiguousarray(c.H,'f')
  g.BindFramebuffer(FRAME,self.bufA);g.Viewport(0,0,w,h)
  g.Clear(0x4100);g.Disable(0xb71)
  p=self.bg;g.UseProgram(p)
  self.vec(p,'dims',dims,4)
  self.vec(p,'plane',U@c.H,3)
  self.vec(p,'contact',(self.anchors-c.T)@c.H,3)
  g.Uniform1f(self.loc(p,'opacity'),c.ground)
  g.DrawArrays(4,0,3)
  g.Enable(0xb71)
  sh,lights=uniforms(st,self.Y,c)
  p=self.geom;g.UseProgram(p)
  self.vec(p,'dims',dims,4)
  g.UniformMatrix3fv(self.loc(p,'H'),1,0,H.ctypes.data)
  self.vec(p,'T',c.T,3);self.vec(p,'sh',sh,4);self.vec(p,'lights',lights,3)
  g.Uniform1f(self.loc(p,'badge'),c.badge)
  g.DrawElements(4,self.count,0x1405,None)
  g.Disable(0xb71)
  g.BindFramebuffer(0x8ca9,self.resolved[subframe][0])
  g.BlitFramebuffer(0,0,w,h,0,0,w,h,0x4000,0x2600)
  if format=='temporal' and subframe!=3:return
  if format in ['yuv','temporal']:
   g.BindFramebuffer(FRAME,self.bufC)
   g.Viewport(0,0,w//4,h+h//2)
   for u in range(4):
    g.ActiveTexture(0x84C0+u);g.BindTexture(TEXTURE,self.resolved[u if format=='temporal' else 0][1])
   g.ActiveTexture(0x84C0)
   g.UseProgram(self.pack);g.Uniform2f(self.loc(self.pack,'dim'),w,h)
   g.DrawArrays(4,0,3)
   g.ReadPixels(0,0,w//4,h+h//2,0x80e1,0x1401,self.yuvbuf.ctypes.data)
   g.checkgl()
   return self.yuvbuf
  g.BindFramebuffer(FRAME,self.resolved[0][0])
  g.ReadPixels(0,0,w,h,0x80e1,0x1401,self.snap.ctypes.data)
  g.checkgl();return self.snap[::-1,:,:3].copy()
