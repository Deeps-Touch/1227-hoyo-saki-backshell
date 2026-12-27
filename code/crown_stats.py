from surface import *
from pathlib import Path
import sys
g=Skin.load(sys.argv[2]+'/model.npz')
for f in sorted(Path(sys.argv[1]).glob('*.npy')):
 z=np.load(f);X=z[:,:3];J=z[:,3:6];d=z[:,6]*z[:,7];s=z[:,7]
 t,a,r=sph(X)
 jp=np.sum(J*axis(t,a),axis=1)*s
 out=r-g.radial(t,a)
 for l in range(0,36,4):
  k=(t>=l)&(t<l+4)&(abs(out)<.55)&(jp>.5)&(jp<1.45)
  if sum(k)<25:continue
  print(f.stem,l,sum(k),np.round(np.percentile(d[k]/jp[k],[10,25,50,75,90]),2),'base',np.round(np.percentile(out[k],[10,90]),2),'views',len(set(z[k,-1])))
print(g.step,'radii',np.round([g.radial(t,0.) for t in range(0,42,4)],3))

