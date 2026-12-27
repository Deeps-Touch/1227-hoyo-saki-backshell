from pathlib import Path
import sys,numpy as np,json,subprocess,os,shutil
def run(folder,run):
 H=Path(__file__).resolve().parents[1];dest=H/folder/'shared';dest.mkdir(parents=True,exist_ok=True)
 G=H/'gs/runs'/run;d=json.load(open(G/'coordinates.json'));B=np.asarray(d['train_from_mm'])
 def tr(x):return (B[:3,:3]@np.array(x)+B[:3,3]).tolist()
 a=[]
 for i,(az,h) in enumerate([(-116,33),(49,50),(-46,43),(15,60),(75,35)]):
  t=np.radians(az);p=np.radians(h);o=[-3.5,3.8,182]
  a.append(dict(time=i,position=tr(o+550*np.array([np.cos(t)*np.cos(p),np.sin(t)*np.cos(p),np.sin(p)])),look_at=tr(o)))
 f=dest/'gs_view.json';f.write_text(json.dumps(dict(format='spirula-render',curve='spline',keyframes=a),indent=1))
 exe=os.environ.get('SPIRULA_EXE',str(H.parent/'Tavern1227/tools/spirula/spirula.exe'))
 subprocess.run([exe,'render',str(f),'--model',str(G/(run+'_display.ply')),'--kind','frames','--size','1600x900','--fps','1','-o',str(dest/'frames'),'--cpu-threads','6','--lang','en','--overwrite'],check=True)
 shutil.copyfile(dest/'frames/frame_00002.png',dest/'scan.png')
if __name__=='__main__':run(*sys.argv[1:])

