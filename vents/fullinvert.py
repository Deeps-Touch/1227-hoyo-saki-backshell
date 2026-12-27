"""Incremental B pose estimates from each independently calibrated ring."""
from register import *
def observations(group,cams):
 group=str(group)
 v={k:v for k,v in cams.items() if k.startswith(group+'/') and (home/'obs'/(k+'.json')).exists()}
 print(group,'calibrated and observed',len(v),flush=True)
 if len(v)<10:return
 export(v,[group],'Bfull'+group)
 results={}
 for kind in ('rings','vents'):
  try:
   s=registration('Bfull'+group,kind,.9 if kind=='rings' else 2.4)
   results[kind]=s
  except Exception as e:print(group,kind,e,flush=True)
 if not results:return
 tracks=json.loads((home/('Bfull'+group+'_tracks.json')).read_text())
 choice='rings' if 'rings' in results and len(results['rings']['matches'])>=8 else 'vents'
 if choice not in results:choice=next(iter(results))
 primary=results[choice]
 R=np.array(primary['R']);t=np.array(primary['t'])
 result=dict(primary,images=len(v),estimates=results)
 ref=json.loads((home/'A69_cad.json').read_text())
 X=np.array([r['center'] for r in ref])
 b=tracks['vents'];B=[i for i in select(b,'vents') if b[i]['high']>=4]
 if not len(B):return
 Y=np.array([b[i]['center'] for i in B])@R.T+t
 D=cdist(Y,X);idx=np.argmin(D,axis=1)
 d=np.min(D,axis=1)
 keep=np.flatnonzero((d<5)&(np.argmin(D,axis=0)[idx]==np.arange(len(Y))))
 result['check_vents']=[dict(src_id=B[i],dst_id=ref[idx[i]]['id'],d_mm=round(d[i],4)) for i in keep]
 if len(keep):
  print('Recheck',group,choice,len(primary['matches']),'vents',len(keep),'of',len(Y),'median',np.round(np.median(d[keep]),3),'quantiles',np.round(np.percentile(d[keep],[10,90]),3),flush=True)
 target=home/('Bfull'+group+'_to_A.json')
 tmp=target.with_suffix('.tmp')
 tmp.write_text(json.dumps(result));os.replace(tmp,target)
 return result
if __name__=='__main__':
 cams=json.loads((home.parent/'pose_next'/'cameras.json').read_text())
 for group in sys.argv[1:]:observations(group,cams)
