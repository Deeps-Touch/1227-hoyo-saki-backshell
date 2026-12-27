"""NEF decode and format check. Reads a representative negative in each group without writing to camera folders."""
from pathlib import Path
import os,sys,io,time,json,csv
import rawpy,numpy as np,cv2 as cv
root=Path(sys.argv[1]);cv.setNumThreads(1)
folder=Path('log/negative');folder.mkdir(exist_ok=True)
for row in sorted(root.iterdir()):
 if not row.is_dir() or not row.name[:3].isdigit():continue
 part=row.name[:3];f=row/'Z8P_0001.NEF';out=folder/(part+'.json')
 if not f.exists() or out.exists():continue
 source=Path('source',part,'0001.json')
 if not source.exists():continue
 info=json.loads(source.read_text());q={k:info.get(k) for k in ['group','time','iso','speed','aperture','lens','orientation']}
 try:
  with rawpy.imread(io.BytesIO(f.read_bytes())) as a:
   x=a.raw_image_visible
   q.update(OK=True,shape=list(x.shape),white=int(a.white_level),black=[int(t) for t in a.black_level_per_channel],color=a.color_desc.decode('ASCII'),camera_WB=list(a.camera_whitebalance))
   y=x[1500:4000,2700:5600];q.update(center_quantile=np.percentile(y,[1,10,50,90,99,99.99]).round(2).tolist(),center_at_white_pct=float(np.mean(y>=a.white_level)*100))
 except Exception as e:q.update(OK=False,error=type(e).__name__+' '+str(e)[:150])
 print(part,q['OK'],q.get('shape'),q.get('error'),flush=True)
 out.write_text(json.dumps(q,indent=1),encoding='utf8')
