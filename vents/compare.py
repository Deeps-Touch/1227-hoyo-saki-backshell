from triangulate import *
def read(g,kind,n=8):
 d=json.loads((home/(str(g)+'_tracks.json')).read_text())
 return np.array([s['center'] for s in d[kind] if s['high']>=n])
def cmp(gs):
 for kind in ['rings','vents']:
  for a,b in combinations(gs,2):
   X=read(a,kind);Y=read(b,kind)
   if not len(X) or not len(Y):continue
   D=cdist(X,Y)
   j=np.argmin(D,axis=1)
   keep=np.min(D,axis=1)<7
   e=X[keep]-Y[j[keep]]
   if not len(e):print(kind,a,b,len(X),len(Y),0);continue
   print(kind,a,b,len(X),len(Y),len(e),'med',np.round(np.median(e,axis=0),3),'norm',np.round(np.percentile(np.linalg.norm(e,axis=1),[10,50,90]),3))
if __name__=='__main__':cmp(sys.argv[1:] or [214,215,216,217])
