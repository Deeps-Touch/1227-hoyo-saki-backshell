from pathlib import Path
import io,json,hashlib,zipfile as zf,numpy as np
root=Path('split27')
def digest(b):return hashlib.sha256(b).hexdigest()
def xml(b):
 with zf.ZipFile(io.BytesIO(b)) as z:
  assert z.testzip() is None
  g=z.read('3D/3dmodel.model')
 assert b'unit="millimeter"' in g
 v=g.split(b'<vertices>')[1].split(b'</vertices>')[0]
 t=g.split(b'<triangles>')[1].split(b'</triangles>')[0]
 def r(s,typ):
  for key in (b'<vertex x="',b'" y="',b'" z="',b'"/>',b'<triangle v1="',b'" v2="',b'" v3="'):
   s=s.replace(key,b' ')
  return np.fromstring(s,sep=' ',dtype=typ).reshape(-1,3)
 return r(v,np.float32)[r(t,np.int32)]
def stl(b):
 assert len(b)==84+50*int.from_bytes(b[80:84],'little')
 return np.frombuffer(b,dtype=[('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')],offset=84)['v']
def run(n):
 ref=root/'examples'/n
 tag=json.loads((ref/'plan.json').read_text())
 kits=root/'kits'
 p,q=[next(kits.glob('*_'+n+'x*_'+t+'.zip')) for t in ['stl','3mf']]
 obs={}
 with zf.ZipFile(p) as a,zf.ZipFile(q) as b:
  assert a.testzip() is None and b.testzip() is None
  for f in a.namelist():
   if not f.endswith('.stl'):
    assert a.read(f)==b.read(f)
    if f.endswith('.html'):assert a.read(f)==next(kits.glob(n+'_*.html')).read_bytes()
    else:
     plan=json.loads(a.read(f))
     assert plan.pop('settings')['headCm']==59 and plan==tag
    continue
   x=a.read(f);y=b.read(f[:-3]+'3mf');name=Path(f).stem.replace('Shell_','')
   if name.startswith(('K','A','B','C','D','E')):assert (ref/'print'/(name+'.stl')).read_bytes()==x
   v=stl(x);u=xml(y);assert np.array_equal(v,u),f
   flat=v.reshape(-1,3).astype(float)
   lo,hi=flat.min(0),flat.max(0)
   assert np.all(hi-lo<=np.array(tag['size'])-6+1e-4) and abs(lo[2])<1e-4,(f,lo,hi)
   obs[f[:-4]]={'faces':len(v),'extents_mm':list((hi-lo).round(5))}
  assert len(obs)==len(tag['parts'])+1+2*len(tag['joints'])
 print(n,'matches',len(obs),flush=True)
 return dict(models=obs,packages={p.name:digest(p.read_bytes()),q.name:digest(q.read_bytes())},all_equal=True)
if __name__=='__main__':
 stats={n:run(n) for n in ('180','200','220','256')}
 (root/'audit'/'kits.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf8')
