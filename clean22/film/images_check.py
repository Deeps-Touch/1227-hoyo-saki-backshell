from pathlib import Path
import numpy as np
from PIL import Image
import json,hashlib
D=Path(__file__).resolve().parent
R=D.parents[1]
files={}
for ip in sorted((R/'v3rev/plates').rglob('*')):
 if not ip.is_file():continue
 p=ip.relative_to(R/'v3rev/plates')
 npth=D/'plates'/p
 with Image.open(npth) as new,Image.open(ip) as old:
  new.load();old.load()
  assert new.size==old.size and new.mode==old.mode
  files[p.as_posix()]=dict(dimensions=new.size,bytes=npth.stat().st_size,sha256=hashlib.sha256(npth.read_bytes()).hexdigest())
assert len(files)==19
prior=np.load(R/'micro/film22/camera-track.npz');after=np.load(D/'camera-track.npz')
same={k:np.array_equal(after[k],prior[k]) for k in prior.files};assert all(same[k] for k in ['eye','targets','basis','width','distance'])
print('views',len(files),'track',same)
(D/'plates-check.json').write_text(json.dumps({'images':files,'same_as_original_camera_track':same},indent=2))
