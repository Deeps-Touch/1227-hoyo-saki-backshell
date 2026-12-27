from triangulate import *
t=json.loads(Path('A_tracks.json').read_text())
idx=[*range(57),58,59,61,63]
X=np.array([t['vents'][i]['center'] for i in idx])
C=np.array([t['rings'][i]['center'] for i in [51,72,55,73]])
u=unit(C[:2].mean(0)-C[2:].mean(0));v=unit(C[0]-C[1]+C[2]-C[3]);n=unit(np.cross(u,v));v=np.cross(n,u)
B=np.array([u,v,n]);T=C.mean(0)
P=(X-T)@B.T
if __name__=='__main__':
 print(B,T);print((C-T)@B.T)
 print(' id x y z nearest-mirror')
 for j in np.argsort(-P[:,1]):
  Q=P[j]*[-1,1,1]
  dist=np.linalg.norm(P-Q,axis=1)
  print(f'{idx[j]:2}',*(f'{p:6.1f}' for p in P[j]),f'{idx[np.argmin(dist)]:2} {np.min(dist):.1f}')
 from plot import plot
 plot(P+[0,0,T[2]],idx,'P.jpg')
