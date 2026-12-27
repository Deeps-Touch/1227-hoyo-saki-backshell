"""Create a single-node satin resin viewer GLB. Does not rebuild the source mesh."""
from visibility import *
from scipy.sparse import csr_matrix
def smooth(v,n,f,A,passes):
 # Split vertex normals from the original GLB delimit crease islands.
 i=f.ravel();j=f[:,[1,2,0]].ravel()
 dp=v[i]-v[j]
 d2=np.einsum('ij,ij->i',dp,dp)
 slope=np.maximum(0.,1.-np.einsum('ij,ij->i',n[i],n[j]))
 delta=np.abs(A[i]-A[j])
 w=np.exp(-96*slope-delta**2/.0055-d2/18.)
 w[(slope>.024)|(delta>.145)|(d2>24)]=0.
 M=csr_matrix((w,(i,j)),shape=(len(v),len(v)),dtype='f')
 M=M+M.T
 M.setdiag(np.asarray(M.sum(axis=1)).ravel()*.46+1.)
 norm=(1./np.asarray(M.sum(axis=1)).ravel()).astype('f')
 B=A.copy()
 for _ in range(passes):B=(M@B)*norm
 # Preserve a little of the unfiltered high-sample result.
 return A*.065+B*.935
def pack(header,blob,rgba):
 acc=header['accessors'][header['meshes'][0]['primitives'][0]['attributes']['COLOR_0']]
 view=header['bufferViews'][acc['bufferView']]
 offset=view['byteOffset']
 old=view['byteLength']
 encoded=rgba.tobytes()
 assert offset%4==0 and old==len(encoded)//2
 blob[offset:offset+old]=encoded
 for b in header['bufferViews']:
  if b.get('byteOffset',0)>offset:b['byteOffset']+=len(encoded)-old
 view['byteLength']=len(encoded)
 acc.update(componentType=5123,normalized=True,min=rgba.min(0).tolist(),max=rgba.max(0).tolist())
 header['buffers'][0]['byteLength']=len(blob)
 h=json.dumps(header,separators=(',',':')).encode()
 h+=b' '*((-len(h))%4)
 return struct.pack('<4s4I',b'glTF',2,28+len(h)+len(blob),len(h),0x4e4f534a)+h+struct.pack('<II',len(blob),0x004e4942)+blob
def build(samples=2048,passes=12):
 _,_,_,v,n,c,f=read(SOURCE)
 raw=bake(samples);mm=v*1000
 B=smooth(mm,n,f,raw,passes)
 # No AO from hardware, no changes to the sole PBR material or the shader.
 rgba=np.full(c.shape,65535,dtype='<u2')
 rgba[:,:3]=np.rint(np.array([222.,141.,113.])*257*np.maximum(B[:,None],.1)**1.14)
 _,head,buf,*_=read(SOURCE)
 payload=pack(head,buf,rgba)
 out=HERE/'main.glb'
 out.write_bytes(payload)
 _,head1,_,x,n1,cc,tri=read(out)
 assert np.array_equal(cc,rgba)
 report={'nodeCount':len(head1['nodes']),'shellVertices':len(x),'triangles':len(tri),'directionsSphere':samples,'edgeAwarePasses':passes,'sourceSHA256':digest(SOURCE.read_bytes()),'glbSHA256':digest(payload),'bytes':len(payload),'colorFormat':'normalized UNSIGNED_SHORT, RGBA'}
 for k,left,right in [('POSITION',v,x),('NORMAL',n,n1),('indices',f,tri)]:
  assert left.tobytes()==right.tobytes()
  report[k]={'bytesIdentical':True,'sha256':digest(left.tobytes())}
 i=f.ravel();j=f[:,[1,2,0]].ravel()
 panel=(np.sum(mm*n,axis=1)<-50)&(np.abs(mm[:,1])<78)&(np.abs(mm[:,0])<80)
 dist=np.linalg.norm(mm[i]-mm[j],axis=1)
 valid=panel[i]&panel[j]&(dist>.5)&(dist<2)&((n[i]*n[j]).sum(1)>np.cos(np.deg2rad(1)))
 report['innerWallSmoothHalfEdges']=int(valid.sum())
 for label,values in [('source',c[:,0].astype('f')),('high',222.*np.maximum(raw,.1)**1.14),('finished',cc[:,0].astype('f')/257)]:
  dv=abs(values[i[valid]]-values[j[valid]])
  report[label]={'delta_R_0_255_P50_P90_P99':np.percentile(dv,[50,90,99]).tolist(),'mean_abs_delta_R':float(dv.mean()),'median_R':float(np.median(values[panel]))}
 (HERE/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
 print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--samples',type=int,default=2048)
 parser.add_argument('--passes',type=int,default=12)
 a=parser.parse_args()
 build(a.samples,a.passes)
