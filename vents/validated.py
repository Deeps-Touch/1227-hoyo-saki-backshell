from sym import *
ring_ids=[*range(51),52,53,54,56,*range(58,71),74,75,79,80,81,82,88,92,103,147]
screws=[51,72,55,73]
if __name__=='__main__':
 data=dict(rings=[dict(id=i,**t['rings'][i]) for i in ring_ids],screws=[dict(id=i,**t['rings'][i]) for i in screws],vents=[dict(id=i,**t['vents'][i]) for i in idx])
 (home/'A_validated.json').write_text(json.dumps(data))
 for kind in data:
  with (home/('A_validated_'+kind+'.csv')).open('w',newline='') as f:
   w=csv.writer(f);w.writerow(['id','x','y','z','support','good','median_px','baseline_deg'])
   for s in data[kind]:w.writerow([s['id'],*s['center'],s['n'],s['high'],s['median_px'],s['baseline']])
  print(kind,len(data[kind]),'median px',np.median([s['median_px'] for s in data[kind]]))

def side_classifier(cameras,record):
 p=np.array(record['center']);n=unit(p-[0,0,211])
 m=np.array([unit(cameras[ob['key']].center-p)@n for ob in record['obs']])
 return 'outside' if np.median(m)>0 else 'inside',round(float(np.median(m)),3),round(float(max(np.mean(m>0),np.mean(m<=0))),3)
if __name__=='__main__':
 cameras={k:Camera(k,v) for k,v in json.loads((home.parent/'pose'/'cameras.json').read_text()).items()}
 side=[]
 for rec in data['rings']:
  rec['side'],rec['cos'],rec['side_agreement']=side_classifier(cameras,rec)
  side.append(rec['side'])
 (home/'A_validated.json').write_text(json.dumps(data))
 with (home/'A_validated_rings.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['id','x','y','z','support','good','median_px','baseline_deg','side','cos','side_agreement'])
  for s in data['rings']:w.writerow([s['id'],*s['center'],s['n'],s['high'],s['median_px'],s['baseline'],s['side'],s['cos'],s['side_agreement']])
 print('outside',side.count('outside'),'inside',side.count('inside'))
