from patches import *
from refine import refine
def compare(group):
 src=str(group)
 T=json.load(open(home/('Bfull'+src+'_to_A.json')))
 raw=json.loads((home/('Bfull'+src+'_tracks.json')).read_text())
 reference=json.loads((home/'A_validated.json').read_text())['rings']
 ref={q['id']:q for q in reference}
 stats={}
 for name,est in T['estimates'].items():
  d=np.array([m['d_mm'] for m in est['matches']])
  stats[name]=dict(n=len(d),median_mm=float(np.median(d)),p90_mm=float(np.percentile(d,90)))
 if 'rings' in T['estimates']:
  t=T['estimates']['rings'];matches=t['matches']
  X0=np.array([raw['rings'][q['src_id']]['center'] for q in matches])
  Y0=np.array([ref[q['dst_id']]['center'] for q in matches])
  hold=[]
  for i in range(len(X0)):
   good=np.arange(len(X0))!=i
   R,z=rigid(X0[good],Y0[good])
   hold.append(np.linalg.norm(R@X0[i]+z-Y0[i]))
  stats['rings']['loo_median_mm']=float(np.median(hold))
  stats['rings']['loo_p90_mm']=float(np.percentile(hold,90))
 d=np.array([m['d_mm'] for m in T['check_vents']])
 stats['check_vents']=dict(n=len(d),median_mm=float(np.median(d)),p90_mm=float(np.percentile(d,90)))
 try:
  pointfit=refine([src],T)
  (home/('Bfull'+src+'_direct.json')).write_text(json.dumps(pointfit))
  R0=np.array(T['R']);R=np.array(pointfit['R'])
  shift0=(X-np.array(T['t']))@R0
  shift1=(X-np.array(pointfit['t']))@R
  delta=np.median(np.linalg.norm(shift0-shift1,axis=1))
  stats['marker_direct']=dict(observations=pointfit['observations'],markers=pointfit['markers'],median_px=pointfit['median_px'],p90_px=pointfit['p90_px'],change_mm=float(delta))
 except Exception as e:print('Direct refinement unavailable:',e)
 print(group,stats)
 (home/('Bfull'+src+'_metrics.json')).write_text(json.dumps(stats))
 return stats
if __name__=='__main__':
 for g in sys.argv[1:]:compare(g)
