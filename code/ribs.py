"""Inner panels traced in a metric azimuthal chart, from 214-218,226. Units mm except trace pixels (2 px/mm on the chart, not on the physical object)."""
from atlas import *
from scipy.interpolate import PchipInterpolator, CubicSpline
from scipy.ndimage import map_coordinates
def line(*pts):
 p=np.array(pts,dtype=float);t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
 return CubicSpline(t,p,bc_type='natural')(np.linspace(0,t[-1],1+int(t[-1]/1.5)))
def sdf(poly,S=2,blur=1):
 mask=np.zeros((1281*S,1281*S),np.uint8)
 cv.fillPoly(mask,[np.rint(poly*S).astype('int32')],1)
 d=(cv.distanceTransform(mask,cv.DIST_L2,5)-cv.distanceTransform(1-mask,cv.DIST_L2,5))/S
 return cv.GaussianBlur(d,(0,0),blur*S) if blur else d
def ramp(x):
 x=np.clip(x,0,1);return x*x*(3-2*x)
def draw_fields():
 # Web limit adjacent to the rim, then individual subtractive panel regions.
 flange=line((635,207),(770,221),(890,277),(978,356),(1046,466),(1080,595),(1084,696),(1068,816),(1038,910),(1004,1001),(978,1053),(927,1085),(803,1087),(641,1085),(465,1079),(333,1063),(282,1025),(237,907),(210,785),(195,686),(199,580),(230,455),(302,352),(393,272),(499,225),(615,207))
 p1=np.vstack([line((388,339),(461,292),(542,262),(633,251),(725,259),(806,288),(881,335)),line((881,335),(822,373),(730,398),(632,406),(527,402),(448,377),(388,339))])
 p2=np.vstack([line((349,380),(456,429),(558,444),(632,448),(737,443),(839,423),(920,373)),line((920,373),(967,431),(1006,513)),line((1006,513),(907,548),(793,579),(641,600),(527,595),(415,572),(271,518)),line((271,518),(303,441),(349,380))])
 p3=np.vstack([line((258,591),(375,621),(505,640),(641,645),(790,640),(918,614),(1022,590)),line((1022,590),(1025,697),(1016,797),(991,878)),line((991,878),(881,900),(746,920),(626,924),(499,915),(385,893),(283,866)),line((283,866),(263,777),(255,675),(258,591))])
 p4=np.vstack([line((309,918),(455,941),(631,954),(816,944),(962,926)),line((962,933),(943,990),(921,1041)),line((921,1041),(815,1048),(751,1049)),line((751,1049),(736,1021),(725,1015)),line((725,1015),(623,1016),(540,1012)),line((540,1012),(528,1019),(510,1045)),line((510,1045),(379,1029),(350,1027)),line((350,1027),(328,980),(309,923))])
 field=line((538,1011),(586,1013),(660,1015),(717,1014),(738,1022),(758,1066),(754,1076),(722,1078),(630,1077),(529,1074),(499,1067),(521,1029),(538,1011))
 boss=line((599,258),(627,255),(663,258),(677,264),(681,285),(677,311),(665,323),(628,325),(594,322),(584,308),(581,279),(587,265),(599,258))
 f=ramp(.5+sdf(flange,blur=1.7)/10.)
 for p in [p1,p2,p3,p4]:f=np.minimum(f,ramp(.5-sdf(p,blur=2.9)/8.))
 f2=ramp(.5+sdf(field,blur=1.8)/4.2)
 f3=ramp(.5+sdf(boss,blur=1.5)/9.)
 return np.stack((f,f2,f3)).astype('float32')
class Thickness:
 def __init__(self,g,wall=3.50,rib=5.50,boss=8.40,plate=6.15,light=0.,fields=None):
  self.g=g;self.wall=wall;self.rib=rib;self.boss=boss;self.plate=plate;self.light=light
  self.map=draw_fields() if fields is None else fields
 def feature(self,X):
  uv=(chart(X)*2+640)*2
  return [map_coordinates(layer,uv.T[::-1],order=1) for layer in self.map]
 def __call__(self,X):
  f,w,b=self.feature(X)
  t=self.wall+(self.rib-self.wall)*f
  # preserve the web and mounting land, thin panel areas only in experimental builds
  if self.light:
   c=(X-ctr)@M.T;z=-c[:,2]
   t-=self.light*ramp((z-43)/28)*np.power(1.-f,1.3)
  t=t+(self.plate-t)*w
  return t+(self.boss-t)*b
def validate(g,th,where='fine'):
 pts=read_csv('vents/A_validated_rings.csv')
 pick=pts[(pts['good']>=5)&(pts['median_px']<1.8)&(pts['side']=='inside')]
 X=xyz(pick);t,a,r=sph(X)
 # Closest normal on outer shell. The 3D ring seats on the inner wall, not the outside envelope.
 for _ in range(3):
  p=g.point(t,a);n=g.normal(t,a);y=((p-X)*n).sum(1)
  t,a,_=sph(X+n*y[:,None])
 depth=th(p)
 e=y-depth
 print('inner marker normal residual pct',np.quantile(abs(e),[.1,.5,.9,1]).round(2))
 np.savetxt(where+'/wall.csv',np.c_[pick['id'],X,chart(p),y,depth,e],fmt='%.4f',delimiter=',',header='mark,x,y,z,u,v,observed_from_outer,design,residual',comments='')
 vis=cv.applyColorMap(np.clip((th.map[0]+th.map[1]*.35+th.map[2]*.6)*148,0,255).astype('uint8'),cv.COLORMAP_VIRIDIS);vis=cv.resize(vis,(1281,1281))
 for v in json.load(open(os.environ.get('HOLES','vents/A69_cad.json'))):
  V=v['center']+np.array(v['profile_mm'])@np.array([v['u'],v['v']])
  cv.fillPoly(vis,[np.rint(640+chart(V)*2).astype('int32')],(9,15,22))
 A=np.arange(0,360,.2);P=g.point(g.rim(A),A)
 cv.polylines(vis,[np.rint(640+chart(P)*2).astype('int32')],True,(240,218,166),3)
 for loc,err in zip(chart(p)*2+640,e):
  x,y=loc.astype(int);cv.circle(vis,(x,y),6,(60,165,220),-1)
  cv.putText(vis,'%.1f'%err,(x+7,y),0,.52,(230,245,250),1,cv.LINE_AA)
 cv.imwrite(where+'/ribs.jpg',cv.resize(vis[110:1150,120:1160],(840,840)))
if __name__=='__main__':
 where=sys.argv[1] if len(sys.argv)>1 else 'fine'
 g=Skin.load(where+'/model.npz')
 th=Thickness(g)
 validate(g,th,where)

