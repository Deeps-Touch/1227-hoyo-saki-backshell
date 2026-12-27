from pathlib import Path
import sys,os,json,time,hashlib
ROOT=Path(__file__).resolve().parents[2]
# Use the published camera path, renderer and encoder. Import this
# version's prep first so every module shares the v2.2 cache directory.
sys.path.insert(1,str(ROOT/'micro'/'film'))
BUILD=ROOT/'micro'/'build'
D=BUILD/'film22'
D.mkdir(exist_ok=True,parents=True)
os.environ.setdefault("OPENBLAS_NUM_THREADS","1")
os.environ.setdefault('OMP_NUM_THREADS','8')
os.environ['__GL_SHADER_DISK_CACHE']='0'
os.environ['__GL_SHADER_DISK_CACHE_PATH']=str(D)
sys.path.insert(0,str(ROOT/'studio'))
from studio import Studio,F,cv,np,poses,hardware,unit
def load(version,samples):
 model=BUILD/version/'photo_frame/back.stl'
 t=time.perf_counter()
 obj=Studio(model,True,samples=samples,cache=D/'cache')
 vid=np.zeros(len(obj.n),np.int32);mat=np.zeros(len(obj.n),np.uint8)
 vid[obj.faceid.ravel()]=obj.f.ravel()
 mat[obj.faceid.ravel()]=np.repeat(obj.face_mats,3)
 obj.vertices=obj.v[vid]
 obj.material=mat
 print('geom',obj.vertices.min(0),obj.vertices.max(0),'AO',obj.ambient.min(),obj.ambient.mean(),obj.ambient.max(),len(obj.n),'time',round(time.perf_counter()-t,2),flush=True)
 return obj
