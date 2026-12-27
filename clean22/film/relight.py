from prep import *
def replace_shell(st,co):
 db=np.load(D/'transport.npz')
 ns=len(db['ambient'])
 assert np.all(st.material[:ns]==0) and np.all(st.material[ns:]!=0)
 assert len(co)==len(st.material)
 a=st.ambient.copy()
 a[:ns]=db['ambient'];co[:ns]=db['directions']
 return a,co
if __name__=='__main__':
 from render import coeffs,denoise,g
 sys.path.insert(0,str(ROOT/'micro/shade23'))
 from build import smooth
 from visibility import read
 glb=ROOT/'micro/shade23/main.glb'
 cache=ROOT/'micro/shade23/visibility_22ae76aa2e66_2048.npy'
 v,n,c,f=read(glb)[3:];ns=len(v)
 raw=np.load(cache)
 b=smooth(v*1000,n,f,raw,12)
 rgba=np.rint(np.array([222.,141.,113.])*257*np.maximum(b[:,None],.1)**1.14).astype('uint16')
 assert np.array_equal(c[:,:3],rgba)
 st=load('v3rev',1024)
 q=json.load(open(ROOT/'v3rev/datum.json'))
 A=np.array(q['world_to_print_rotation_rows']);C=np.array(q['origin_mm'])
 p=((st.vertices[:ns]-C)@A.T)*[-1,-1,1]+[0,0,48]
 normals=(st.n[:ns]@A.T)*[-1,-1,1]
 delta=np.linalg.norm(v*1000-p,axis=1).max();nn=np.linalg.norm(n-normals,axis=1).max()
 assert delta<.00002 and nn<.000001 and np.array_equal(f,st.faceid[:len(f)])
 assert np.all(st.material[:ns]==0) and np.all(st.material[ns:]!=0)
 # Resin diffuse from exactly the high-sample shell of v2.3. Keep the dedicated lock channels.
 st23=Studio(ROOT/'v23/photo_frame/back.stl',False,1024,cache=D/'cache')
 assert np.array_equal(st23.n,st.n[:ns]) and np.array_equal(st23.faceid,f)
 st23.material=st.material[:ns];st23.vertices=st.vertices[:ns]
 _,co=coeffs(st23);_,co=denoise(st23,co)
 np.savez(D/'transport.npz',ambient=b,directions=co)
 report=dict(shell_nodes=ns,hardware_nodes=len(st.material)-ns,faces=len(f),indices_identical=True,max_vertex_delta_mm=float(delta),max_normal_delta=float(nn),glb_resin_rgb16_bit_identical=True,ambient_directions=2048,edge_aware_passes=12,directional_samples=1024,resin_glb_sha256=hashlib.sha256(glb.read_bytes()).hexdigest(),shell_sha256=hashlib.sha256(st.model.read_bytes()).hexdigest(),raw_bake_sha256=hashlib.sha256(cache.read_bytes()).hexdigest(),directional_model='v2.3 bare resin. Retain direct latch visibility for metal surfaces.')
 print(report,flush=True)
 (D/'light-check.json').write_text(json.dumps(report,indent=2))
 g.shutdown()
