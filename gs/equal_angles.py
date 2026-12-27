"""Cross-resolution audit, same measured viewpoints and fixed reference in both comparisons."""
import sys,os,csv,json
from pathlib import Path
import numpy as np
import cv2 as cv
cv.setNumThreads(1)
root=Path(__file__).resolve().parent
def load(d):
 p=root/'runs'/d
 q={v['key']:v for v in json.loads((root/d/'views.json').read_text())['views'] if v['split']=='eval'}
 rows={r['key']:int(r['index']) for r in csv.DictReader((p/'scores.csv').open(encoding='utf-8-sig'))}
 assert set(rows)==set(q)
 def read(k,mode='render'):
  src=p/('eval-'+mode+'-%05d.png'%rows[k]);a=cv.imread(str(src),0 if mode=='mask' else 1)
  assert a is not None;return cv.resize(a,(960,960),interpolation=cv.INTER_AREA)
 return q,read
def main(old,new,folder):
 folder=Path(folder);folder.mkdir(exist_ok=True,parents=True)
 a,reader_a=load(old);b,reader_b=load(new)
 rows=[]
 for k in sorted(set(a)&set(b)):
  if k[:3]>='223':continue
  def normalized(r):
   w=r['width'] if 'width' in r else 0
   m=np.asarray(r['Kcv']);m[:2,2]+=.5
   return m[:2]
  assert np.allclose(a[k]['center_mm'],b[k]['center_mm']) and np.allclose(a[k]['R'],b[k]['R'])
  assert np.allclose(normalized(a[k])/1216,normalized(b[k])/1344,atol=1e-6),k
  m=reader_a(k,'mask')==255
  m=cv.erode(m.astype('uint8'),np.ones((7,7),'uint8')).astype(bool)
  gt=reader_a(k,'gt')[m].astype('float32')
  def error(u):
   d=np.abs(u[m].astype('float32')-gt)
   return float(np.mean(d)),float(-10*np.log10(np.mean((d/255.)**2)))
  ma,pa=error(reader_a(k));mb,pb=error(reader_b(k))
  rows.append(dict(key=k,n=int(m.sum()),v10_mae=ma,v15_mae=mb,v10_psnr=pa,v15_psnr=pb,delta=pb-pa))
 assert len(rows)==27
 with open(folder/'matched_views.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
 summary={q:float(np.mean([r[q] for r in rows])) for q in ['v10_mae','v15_mae','v10_psnr','v15_psnr','delta']}
 summary.update(n=len(rows),wins=sum(int(r['delta']>0) for r in rows),size=960,erode_px=3,ref='union')
 (folder/'matched_views.json').write_text(json.dumps(summary,indent=1));print(summary)
if __name__=='__main__':main(*sys.argv[1:])
