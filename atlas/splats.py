from pathlib import Path
import os,re,sys,numpy as np,subprocess as sp,zipfile,shutil,json
here=Path(__file__).resolve().parent;H=here.parent
exe=Path(os.environ.get('SPIRULA_EXE',str(H.parent/'Tavern1227/tools/spirula/spirula.exe')))
def convert(name,folder):
 path=H/'gs/runs'/name
 folder.mkdir(exist_ok=True,parents=True)
 src=path/(name+'_display.ply');out=folder/'web.sog';lite=folder/'lite.sog'
 with src.open('rb') as f:hdr=f.read(8192).split(b'end_header\n')[0]+b'end_header\n'
 count=int(re.search(rb'element vertex\s+(\d+)',hdr)[1]);keys=re.findall(rb'property float (\w+)',hdr)
 assert src.stat().st_size==len(hdr)+count*len(keys)*4
 c=np.memmap(src,'<f4','r',offset=len(hdr),shape=(count,len(keys)));assert np.isfinite(c).all()
 a=1/(1+np.exp(-np.clip(c[:,keys.index(b'opacity')],-30,30)))
 s=np.sort(np.exp(np.clip(c[:,keys.index(b'scale_0'):keys.index(b'scale_0')+3],-25,8)),axis=1)
 importance=np.sqrt(s[:,1]*s[:,2]).clip(.00025,.022)**.86*a**1.12
 n=min(115000,round(.55*count));ix=np.sort(np.argpartition(importance,-n)[-n:])
 slim=folder/'lite.ply'
 with slim.open('wb') as f:
  f.write(re.sub(rb'element vertex\s+\d+',('element vertex '+str(n)).encode(),hdr))
  c[ix].tofile(f)
 for raw,dst,qty,palette in [(src,out,count,16384),(slim,lite,n,4096)]:
  if not dst.exists():
   sp.run([str(exe),'export',str(raw),str(dst),'--y-up','0','--sog-version','2','--sh-palette',str(palette),'--cpu-threads','8','--lang','en'],check=True)
  with zipfile.ZipFile(dst) as z:
   assert z.testzip() is None;assert json.loads(z.read('meta.json'))['count']==qty
  print(dst.name,dst.stat().st_size,'bytes',qty)
 (folder/'info.json').write_text(json.dumps(dict(total=count,lite=n,model=name)))
if __name__=='__main__':convert(sys.argv[1],Path(sys.argv[2]))
