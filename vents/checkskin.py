from triangulate import *
sys.path.insert(0,str(home.parent/'code'))
from surface import Skin,sph,axis,O
def evaluate(file,skinfile):
 d=json.loads(file.read_text())
 g=Skin.load(skinfile)
 X=np.array([r['center'] for r in d])
 N=np.array([r['n'] for r in d])
 t,a,r=sph(X);p=g.point(t,a);n=g.normal(t,a)
 offset=np.sum(n*(p-X),axis=1)
 tilt=angle(n,N)
 for j,z in enumerate(d):
  if abs(offset[j]-1.75)>.7 or tilt[j]>9 or t[j]<27:print(z['id'],round(float(t[j]),1),round(float(offset[j]),2),round(float(tilt[j]),2),z['status'])
 print('offset',np.percentile(offset,[0,10,25,50,75,90,100]))
 print('angle',np.percentile(tilt,[0,10,25,50,75,90,100]))
 return X,N,p,n
if __name__=='__main__':evaluate(home/'A69_cad.json',home.parent/'fine'/'skin.npz')
