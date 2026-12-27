"""Local-only turntable capture viewer. No external services or image uploads."""
from geo import *
import base64,concurrent.futures as cf
cv.setNumThreads(1)
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def main(tables,aligned,out):
 out=Path(out);out.mkdir(exist_ok=True,parents=True)
 folder=Path(tables);info=load(folder/'fit.json')['groups']
 a=load(folder/'cameras.json');C=camdata(aligned);assert set(C)==set(a)
 meta=json.load(open('v1/datum.json'));O=np.array(meta['origin_mm'])
 B=np.array(meta['world_to_print_rotation_rows'])
 center3=O+B.T@np.array([0.,0.,-53.])
 cache=Path('qc/scrubber');cache.mkdir(exist_ok=True)
 def one(k):
  v=C[k];p=project([center3],v)[0]/2
  F=v[0][0,0]/(v[2]@center3+v[3])[2]
  rad=F*185/2
  s=310/rad
  M=np.c_[np.eye(2)*s,310.-p*s]
  dest=cache/(k.replace('/','_')+'_'+str(round(p[0]*100))+'_'+str(round(p[1]*100))+'_'+str(round(s*10000))+'.webp')
  if not dest.exists():
   im=cv.imread('source/'+k+'.jpg',cv.IMREAD_REDUCED_COLOR_2)
   img=cv.warpAffine(im,M,(620,620),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT,borderValue=(28,31,32))
   assert cv.imwrite(str(dest),img,[cv.IMWRITE_WEBP_QUALITY,80])
  q=a[k];w=B@(center(v)-center3)
  return dict(n=k[4:],ang=round(q['angle'],4),az=round(float(np.degrees(np.arctan2(w[1],w[0])))%360,3),tags=q['n'],err=round(q['err'],3) if q['err']!=None else None,source=q.get('method','tags'),img=base64.b64encode(dest.read_bytes()).decode())
 with cf.ThreadPoolExecutor(4) as pool:rows=dict(zip(a,pool.map(one,a)))
 result=[]
 for q in info:
  g=q['group'];items=[r for k,r in rows.items() if k[:3]==g]
  result.append(dict(g=g,pitch=round(q['dip'],2),step=round(q['step_mean'],3),span=round(q['span'],3),gap=round(q['remainder'],3),frames=items))
 doc=(Path(__file__).parent/'turnview.html').read_text(encoding='utf-8-sig')
 (out/'转台实拍角度.html').write_text(doc.replace('__CAPTURE__',json.dumps(result,separators=(',',':'))),encoding='utf8')
 print('Written',len(rows),'photographs',len(result),'groups')
if __name__=='__main__':main(*sys.argv[1:])

