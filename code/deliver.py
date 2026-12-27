"""Assemble the workspace handoff by curated folders and verify every delivered file."""
from pathlib import Path
import sys,hashlib,shutil,os,json,zipfile,re,time
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def ship(out,workspace,version='v1',gs='union',stage='print'):
 main=Path(out);eng=Path(workspace)
 D=Path(version);G=Path('gs/runs')/gs;data=Path('gs')/gs;printlog=eng/'05_打印件与检查'/version
 def cp(f,p=None):
  if isinstance(f,str):f=Path(f)
  assert f.is_file(),f
  if p is None:p=main/f.name
  p=Path(p);p.parent.mkdir(exist_ok=True,parents=True)
  if p.exists() and p.stat().st_size==f.stat().st_size and digest(p)==digest(f):return
  tmp=p.with_name(p.name+'.inprogress')
  shutil.copyfile(f,tmp)
  assert digest(tmp)==digest(f),p
  tmp.replace(p)
 def group(to,*patterns):
  for pat in patterns:
   files=[p for p in Path('.').glob(str(pat)) if p.is_file()]
   for p in files:cp(p,to/p.name)
 if stage=='print':
  for label,name in [('v1.2_原厚裸壳','back'),('v1.2_原厚裸壳','solid'),('v1.3_双锁试条','mark'),('v1.3_双锁试条','strip'),('v1.4_轻量实验','light')]:
   for suffix in ('.3mf','.stl'):
    p=D/(name+suffix);cp(p,main/label/p.name)
  for label,name in zip(('v1.1_装配预览','v1.2_原厚裸壳','v1.3_双锁试条','v1.4_轻量实验'),('assembly','back','strip','light')):
   cp(D/'views'/(name+'.glb'),main/label/('查看_'+name+'.glb'))
  for f in sorted((D/'shop').glob('*.*')):cp(f,main/'00_试印工单与小样'/f.name)
  cp(Path('study/final01/轻量化对比.html'),main/'v1.4_轻量实验/轻量化对比.html')
  group(printlog,D/'*.json',D/'*.log','log/v1.log')
  for f in (D/'check').glob('*/*'):
   if f.is_file():cp(f,printlog/'check'/f.parent.name/f.name)
  group(printlog/'装配',D/'photo_frame/*.png')
  group(printlog/'仿真','study/final01/*.csv','study/final01/*.html','study/final01/*.json','study/final01/*.png','study/复跑说明.md','log/study.log')
  group(printlog/'内外壁','full/*.csv','full/*.npz','full/*.jpg','log/full.log')
  group(printlog/'原片复核','compare/'+version+'/*')
  group(main/'06_实拍核对','compare/'+version+'/*.png','compare/'+version+'/*.md','full/ribs.jpg')
  group(eng/'04_多视图配准'/version,'aligned/*.json','aligned/tables/frames.csv','aligned/tables/corners.csv','aligned/tables/fit.json','vents/Bfinal*.*','vents/A_validated_rings.csv','qc/rings.jpg')
  group(eng/'04_多视图配准'/version/'通风孔','vents/qaflip/Bfinal*.jpg','vents/通风孔与环标测量.md')
  group(eng/'04_多视图配准'/version/'补充角度','compare/partial/group223/*.md','compare/partial/group223/*.csv','compare/partial/group223/*.json','compare/partial/group223/board/check.jpg')
  group(eng/'02_尺寸复测与打印/细节测量','detail/*.md','detail/*.csv')
  group(eng/'02_尺寸复测与打印/细节测量/局部','detail/local/*.json','detail/local/*.jpg')
  group(eng/'02_尺寸复测与打印/细节测量/证据','detail/proof/*.jpg','detail/proof/*.png')
  group(eng/'01_采集检查/原片台账','log/verified_input.csv','log/wave.json')
  group(eng/'01_采集检查/原片台账/NEF抽检','log/negative/*.json')
 elif stage=='render':
  group(main/'v1.1_装配预览',D/'studio/*.png',D/'shared/assembly.mp4')
  group(main/'v1.2_原厚裸壳',D/'shared/back.png')
  group(main/'v1.3_双锁试条',D/'shared/strip.png')
  group(main/'v1.4_轻量实验',D/'shared/light.png')
  group(main/'06_实拍核对',D/'comparison/*.jpg')
 elif stage=='scan':
  scans=main/'v1.0_照片重建'
  cp(G/(gs+'_display.ply'),scans/'hoyo-scan.ply')
  cp(G/(gs+'_mm_display.ply'),scans/'hoyo-scan_毫米坐标.ply')
  group(scans,D/'splat/web.sog',G/'coordinates.json',G/'scores.json',D/'shared/scan.png')
  info=eng/'06_高斯重建'/gs
  group(info,G/'*.json',G/'*.csv',G/'*.jpg',G/'*.tar',G/(gs+'.ply'),data/'init.json',data/'views.json',data/'sparse/0/*.txt','gs/logs/'+gs+'.*')
 elif stage=='notes':
  group(main,D/'report/*.md',D/'report/*.html',D/'report/*.csv')
  group(eng/'07_复跑资料',D/'report/*.zip')
  lines=[]
  for f in sorted(main.rglob('*')):
   if f.is_file() and f.name!='SHA256.txt' and f.suffix!='.inprogress':lines.append(digest(f)+'  '+f.relative_to(main).as_posix())
  (main/'SHA256.txt').write_text('\n'.join(lines)+'\n',encoding='utf8')
  print('manifest',len(lines))
 print('Verified',stage,time.strftime('%F %T'))
if __name__=='__main__':ship(*sys.argv[1:])
