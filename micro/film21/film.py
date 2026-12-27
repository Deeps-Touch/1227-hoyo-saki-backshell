"""Continuous 58-second product study of the corrected v2.1 shell, in 60p."""
from prep import D
from cams import *
from encoder import encoder,program
from studio import igl
import argparse
fps=60;frames=int(fps*duration);width,height=2560,1440
output=D/'Hoyo_v2.1_Assembly_1440p60.mp4'
temp=D/'encoding.mp4'
def preflight(s):
 C=[pose(j/fps) for j in range(frames)]
 eyes=np.stack([v.eye() for v in C])
 H=np.stack([v.H for v in C])
 targets=np.stack([v.T for v in C])
 wide=np.array([v.width for v in C]);dist=np.array([v.dist for v in C])
 assert np.isfinite(eyes).all() and np.isfinite(H).all()
 assert np.max(np.abs(H.transpose(0,2,1)@H-np.eye(3)))<1e-5
 clearance=np.sqrt(igl.point_mesh_squared_distance(eyes,s.v.astype('d'),s.f.astype('int64'))[0])
 # Verify near-plane clearance and full-frustum coverage across all frames.
 y,x=np.mgrid[-.5:.501:17j,-.5:.501:31j]
 uv=np.column_stack((x.ravel(),y.ravel()*9/16))
 field=[];near=[]
 for i in range(0,frames,160):
  j=min(i+160,frames)
  rays=uv@H[i:j,:,:2].transpose(0,2,1)
  rays=rays*wide[i:j,None,None]-H[i:j,None,:,2]*dist[i:j,None,None]
  rays=unit(rays.reshape(-1,3))
  origins=np.repeat(eyes[i:j].astype('f'),len(uv),axis=0)
  result=s.scene.run(origins,rays,output=True)
  mask=(result['primID']>=0).reshape(j-i,-1)
  field.extend(mask.mean(axis=1))
  near.extend(np.where(mask,result['tfar'].reshape(mask.shape),np.inf).min(axis=1))
 stats={'frames':len(C),'per_frame_ray_grid':[31,17],'clearance_mm':float(clearance.min()),'min_visible_fraction':float(min(field)),
  'min_depth_mm':float(min(near)),'min_camera_distance_time':float(clearance.argmin()/fps),
  'max_angle_step_deg':float(np.rad2deg(np.arccos(np.clip((H[1:,:,2]*H[:-1,:,2]).sum(1),-1,1))).max()),
  'max_optical_step_pct':float(100*np.abs(np.diff(np.log(wide/dist))).max())}
 print('preflight',stats,flush=True)
 assert min(near)>5 and clearance.min()>5 and min(field)>.05
 np.savez_compressed(D/'camera-track.npz',eye=eyes,targets=targets,basis=H,width=wide,distance=dist,clearance=clearance,visibility=field)
 return stats
def main(software=False):
 if output.exists() or temp.exists():
  raise FileExistsError(f'Move any existing MP4 files from {D} before a fresh render.')
 program('ffmpeg')
 stamp=time.perf_counter()
 s=load('v3next',1024)
 stats=preflight(s)
 r=Rig(s,width,height,8)
 print('render started',time.ctime(),round(time.perf_counter()-stamp,1),flush=True)
 p=encoder(temp,width,height,fps,software)
 begin=time.perf_counter()
 offsets=np.array([-.1875,-.0625,.0625,.1875])
 try:
  for j in range(frames):
   seconds=(j+offsets)/fps
   pix=r.render4([pose(t) for t in seconds])
   p.stdin.write(memoryview(pix))
   if (j+1)%120==0:
    elapsed=time.perf_counter()-begin
    print('written',j+1,'/',frames,'time',round(elapsed,2),'ETA',round(elapsed*(frames/(j+1)-1),1),flush=True)
 finally:
  p.stdin.close()
  if p.wait():raise RuntimeError('encoder error')
  g.shutdown()
 if temp.stat().st_size<8_000_000:raise ValueError('unexpectedly small output')
 stats.update(file=output.name,fps=fps,duration_s=duration,width=width,height=height,temporal_samples=4,frame_offsets=offsets.tolist(),MSAA=8,
  source=s.model.relative_to(ROOT).as_posix(),source_sha256=hashlib.sha256(s.model.read_bytes()).hexdigest(),assembly=True,directions=1024,
  video_codec='H.264 High x264' if software else 'H.264 High NVENC P7',audio=False,output_bytes=temp.stat().st_size,
  approx_Mbps=round(temp.stat().st_size*8/1e6/duration,3),render_seconds=round(time.perf_counter()-begin,3))
 (D/'production.json').write_text(json.dumps(stats,indent=2),encoding='utf-8')
 temp.replace(output)
 print('finished',stats,flush=True)
if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('--software',action='store_true',help='Use libx264 for encoding. Rendering still requires Windows and OpenGL 4.3 with 8x MSAA.')
 args=parser.parse_args()
 main(args.software)
