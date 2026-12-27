from pathlib import Path
import sys,json,shutil,subprocess
sys.path[:0]=['code','micro','atlas','studio']
ver=sys.argv[1];v='v'+ver;base=Path(v);n='v'+str(int(ver)-18);k=n+'-back'
air=ver=='24';color='145.,192.,213.' if air else '69.,137.,151.'
mult='.89,1.13,.84' if air else '.30,.66,.48'
if ver=='26':color='150.,144.,183.';mult='.89,.705,.775'
def prep():
 for source in [*Path('micro/film23').glob('*.py'),Path('micro/catalogue23.py'),Path('micro/fast23.py'),Path('micro/shade23/build.py'),Path('micro/shade23/visibility.py')]:
  dest=Path(str(source).replace('23',ver));dest.parent.mkdir(exist_ok=True)
  t=source.read_text(encoding='utf-8-sig')
  for key in ['catalogue','fast','film','shade','v']:t=t.replace(key+'23',key+ver)
  t=t.replace('v2.3','v2.'+ver[-1]).replace('_Bare_',('_Air_' if air else '_WingR_' if ver=='26' else '_Wing_')).replace('v3rev/views/back.glb',v+'/views/input.glb').replace('222.,141.,113.',color).replace('222.*np.maximum(',color.split(',')[0]+'*np.maximum(').replace('lo*1e6<=size<=hi*1e6','.65*lo*1e6<=size<=1.3*hi*1e6')
  t=t.replace(' if(mat>0)', ' color=color.bgr*vec3('+mult+');\n if(mat>0)')
  if source.name=='render.py' and 'color=color.bgr' not in t:t=t.replace('*(1.-ao)+refl;','*(1.-ao)+refl;\n color=color.bgr*vec3('+mult+');')
  if 'catalogue' in dest.name:
   t=t.replace("sys.path.insert(0,'studio')","sys.path[:0]=['micro/stage"+ver+"','studio']")
   folder=Path('micro/stage'+ver);folder.mkdir(exist_ok=True)
   q=Path('studio/studio.py').read_text(encoding='utf-8-sig').replace("if self.model.stem=='light':","if True:").replace('.89,1.13,.84',mult).replace('Path(__file__).resolve().parents[1]','Path(__file__).resolve().parents[2]').replace('Path(__file__).resolve().parent.parent','Path(__file__).resolve().parents[2]')
   (folder/'studio.py').write_text(q,encoding='utf8')
  dest.write_text(t,encoding='utf8')
def display_ext():
 from display import display
 p=base/'views';p.mkdir(exist_ok=True)
 if not (p/'input.glb').exists():display(base/'photo_frame/back.stl',p/'input.glb',False,tuple(map(float,color.split(','))),False)
 root=Path('micro/shade'+ver)
 subprocess.run([sys.executable,'-B',str(root/'build.py')],check=True)
 shutil.copyfile(root/'main.glb',p/'back.glb')
def pack_mesh():
 from meshpack import one
 d=Path('atlas/site/print/models')
 def save(p,obj):p.write_bytes((json.dumps(obj,ensure_ascii=False,indent=1)+'\n').encode())
 parts=json.loads((d/'parts.json').read_bytes());q=json.loads((d/'holes.json').read_bytes())
 parts[k]=one(base,'back',k,d)
 q['blanks'][k+'-blank']=one(base/'solid','solid',k+'-blank',d)
 q['sourceToBlank'][k]=k+'-blank';q['reference'][n]='v2'
 save(d/'parts.json',parts);save(d/'holes.json',q)
if __name__=='__main__':
 for x in sys.argv[2:]:{'prep':prep,'pack':pack_mesh,'glb':display_ext}[x]()
