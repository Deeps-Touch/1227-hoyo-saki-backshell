"""Inspect finished Nikon pairs independently of duplicates, hidden indices and network placeholders."""
from pathlib import Path
import json,sys,os,subprocess,numpy as np,time,re,csv,shutil
def inventory(root):
 rows=[];groups={};pending=[];duplicates=0;aux=[]
 for folder in sorted(root.iterdir()):
  if not folder.is_dir() or not folder.name[:3].isdigit():continue
  g=folder.name[:3];seats={};groups[g]=seats
  for f in sorted(folder.iterdir()):
   if not f.is_file():continue
   name=f.name
   if name.endswith('.downloading'):pending.append([g,name]);continue
   if re.search(r'[\(（]\d+[\)）]$',f.stem):duplicates+=1;continue
   m=re.fullmatch(r'Z8P_(\d{4})\.(JPG|NEF)',name.upper())
   if not m:aux.append([folder.name,name,f.stat().st_size]);continue
   v=f.stat();n,ext=m.groups()
   ok=v.st_size>500000
   seats.setdefault(n,{})[ext]=v.st_size if ok else 0
   rows.append([folder.name,name,v.st_size,v.st_mtime_ns])
 result=[]
 for g,data in groups.items():
  jpg=[n for n,x in data.items() if x.get('JPG')];nef=[n for n,x in data.items() if x.get('NEF')];full=set(jpg)&set(nef)
  issues=sorted(set('%04d'%i for i in range(1,1+max(map(int,data),default=0)))-full)
  sub=[json.loads(f.read_text()) for f in sorted(Path('source',g).glob('*.json')) if f.stem in jpg]
  stats=np.array([len(i['tags']) for i in sub])
  result.append(dict(group=g,jpg=len(jpg),nef=len(nef),pairs=len(full),read=len(sub),errors=issues,mean_tags=float(np.round(stats.mean(),2)) if len(sub) else 0,notags=int((stats==0).sum()),size=sum(sum(x.values()) for x in data.values())))
 health=dict(time=time.strftime('%F %T'),groups=result,total=sum(r['pairs'] for r in result),originals=len(rows),other=len(aux),size=sum(r[2] for r in rows),pending=len(pending),ignored=duplicates,aux=aux)
 Path('log/wave.json').write_text(json.dumps(health,indent=1,ensure_ascii=False),encoding='utf8')
 with open('log/verified_input.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['folder','source','bytes','modified_ns']);w.writerows(rows)
 return health
if __name__=='__main__':
 h=inventory(Path(sys.argv[1]))
 for r in h['groups']:
  if r['jpg']:print(r['group'],'JPG/NEF/Read=%d/%d/%d'%(r['jpg'],r['nef'],r['read']),'tagavg',r['mean_tags'],'notags',r['notags'],'missing',r['errors'][:4])
 print(h['time'],h['originals'],h['other'],round(h['size']/2**30,3),'GiB, pending',h['pending'],'ignored',h['ignored'])
