from patches import *
def check(g,T):
 S=json.load(open('B'+str(g)+'_tracks.json'))
 R=np.array(T['R']);t=np.array(T['t'])
 for kind in ['rings','vents']:
  tracks=S[kind]
  ids=[i for i,r in enumerate(tracks) if r['high']>=4 and r['median_px']<3.5]
  V=json.load(open('A_validated.json'))['rings'] if kind=='rings' else base
  X=np.array([v['center'] for v in V])
  Y=np.array([tracks[i]['center'] for i in ids])@R.T+t
  D=cdist(Y,X); idx=np.argmin(D,axis=1)
  near=np.min(D,axis=1)<12
  print(kind,len(Y),near.sum())
  for i in np.flatnonzero(near)[:24]:
   d=Y[i]-X[idx[i]]
   print(f'{ids[i]:3} {V[idx[i]]["id"]:3}',np.round(Y[i],1),'delta',np.round(d,2),'n',round(d@unit(Y[i]-[0,0,210]),1))
if __name__=='__main__':
 g=sys.argv[1]
 check(g,read_transform(g))
