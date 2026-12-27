"""Serialize audited print STL indexed, lossless at its original binary32 precision."""
from pathlib import Path
import sys,os,hashlib,json,gzip,struct,numpy as np
here=Path(__file__).resolve().parent
def one(src,part,key,out):
 f=src/(part+'.stl');b=f.read_bytes();audit=json.loads((src/(part+'_audit.json')).read_text())
 assert hashlib.sha256(b).hexdigest()==audit['stl_sha256']
 n=struct.unpack_from('<I',b,80)[0];assert len(b)==84+50*n
 v=np.ndarray((n,3,3),dtype='<f4',buffer=b,offset=96,strides=(50,12,4)).reshape(-1,3)
 points,ix=np.unique(v,return_inverse=True,axis=0);ix=ix.reshape(-1,3).astype('<u4')
 assert np.array_equal(v,points[ix].reshape(-1,3))
 msg=struct.pack('<4sIII',b'KIG1',len(points),n,0)+points.astype('<f4').tobytes()+ix.tobytes()
 gz=gzip.compress(msg,compresslevel=6,mtime=0)
 p=out/(key+'.bin');p.write_bytes(gz)
 print(key,n,'faces',len(gz),'bytes',flush=True)
 return dict(url='models/'+p.name,hash=hashlib.sha256(gz).hexdigest(),stl=audit['stl_sha256'],faces=n,vertices=len(points),size=audit['extents'],cm3=audit['volume_cm3'],bytes=len(gz))
def main():
 out=here/'site/print/models';out.mkdir(parents=True,exist_ok=True);d={}
 for group in ['v2','v1']:
  for p in ['solid','back','mark','strip','light']:
   key=group+'-'+p;src=here.parent/group
   d[key]=one(src,p,key,out)
 d['v2-balance']=one(here.parent/'balanced','light','v2-balance',out)
 (out/'parts.json').write_text(json.dumps(d,indent=1))
if __name__=='__main__':main()
