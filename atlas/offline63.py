from pathlib import Path
import json,base64,re,sys
d=Path(__file__).parent/'site';site=d/'print';v=d/'vendor'
read=lambda p:p.read_text(encoding='utf-8-sig')
def b64(p):return base64.b64encode(p.read_bytes()).decode()
def lit(x):return json.dumps(x,ensure_ascii=False).replace('<','\\u003c')
def main():
 h=read(site/'index.html').replace('?v=53','').replace('?v=56','').replace('?v=58','').replace('?v=59','').replace('?v=63','')
 h=h.replace('<link rel="stylesheet" href="./work.css">','<style>'+read(site/'work.css')+'</style>')
 h=h.replace('<link rel="stylesheet" href="./split.css">','<style>'+read(site/'split.css')+'</style>')
 h=h.replace('../mark.svg','data:image/svg+xml;base64,'+b64(d/'mark.svg'))
 h=re.sub(r'<script type="importmap">.*?</script>','',h)
 h=h.replace('<script defer src="../vendor/lucide.min.js"></script>','').replace('<script type="module" src="./work.js"></script>','')
 h=h.replace('../#work/hoyo-backshell-v16','https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v16')
 h=h.replace('河妖 · Kigurumi 后壳','河妖 · Kigurumi 后壳　/　离线版')
 mods=[
 ('./three.core.min.js',v/'three.core.min.js'),('three',v/'three.module.min.js'),('../vendor/OrbitControls.js',v/'OrbitControls.js'),
 *[('./'+a+'.js',site/(a+'.js')) for a in ['materials','geometry','export','slicer','viewport','worker','mounts','drillWorker','earcut','splitCore','splitCoupon','splitExport','splitView','splitWorker','splitPanel','work']]]
 license='\n'.join(read(v/(n+'-LICENSE.txt')) for n in ['three','lucide'])
 license+='\n'+read(site/'earcut-LICENSE.txt')
 raw={k:read(p).replace('?v=53','').replace('?v=56','').replace('?v=58','').replace('?v=59','').replace('?v=63','') for k,p in mods}
 raw['./drillWorker.js']=read(site/'drill.js').replace('export function','function')+'\n'+re.sub('^import .*?;','',raw['./drillWorker.js'],flags=re.M)
 raw['./work.js']=raw['./work.js'].replace("new Worker('./drillWorker.js',{type:'module'})","new Worker('./drillWorker.js')").replace("calibration=await(await fetch('models/holes.json')).json();","calibration=globalThis.hoyoCalibration;")
 holeData=read(site/'models/holes.json')
 raw['./work.js']=raw['./work.js'].replace("'../#work/","'https://deeps-touch.github.io/splat-atlas/#work/").replace('history.replaceState(null,\'\',a);','')
 # Local data is used only by calls for the embedded geometry. No localhost service is needed.
 # Classic, self-contained blob worker so file:// launches do not request child module URLs.
 local=''
 for ident,names in [('geometry','orient,layerZ'),('export','zip,threeMF,stl'),('slicer','slice,svg')]:
  sub=raw['./'+ident+'.js'].replace('export function','function').replace('export async function','async function')
  local+='const {'+names+'}=(()=>{'+sub+'\n;return {'+names+'}})();\n'
 raw['./worker.js']=local+re.sub('^import .*?;','',raw['./worker.js'],flags=re.M)
 raw['./work.js']=raw['./work.js'].replace("new Worker('./worker.js',{type:'module'})","new Worker('./worker.js')")
 blocks=''
 for key,names in [('earcut','earcut'),('splitCore','tenon,laidOut,buildPlan,certify'),('splitCoupon','makeCoupon'),('export','zip,stl,threeMF'),('splitExport','output')]:
  sub=re.sub('^import .*?;','',raw['./'+key+'.js'],flags=re.M)
  sub=re.sub(r'^export (?:default )?', '',sub,flags=re.M)
  blocks+='const {'+names+'}=(()=>{'+sub+'\n;return {'+names+'}})();\n'
 raw['./splitWorker.js']=blocks+re.sub('^import .*?;','',raw['./splitWorker.js'],flags=re.M)
 raw['./splitPanel.js']=raw['./splitPanel.js'].replace("new Worker('./splitWorker.js',{type:'module'})","new Worker('./splitWorker.js')")
 records=read(site/'models/parts.json')
 meshes={q['url']:b64(site/q['url']) for q in json.loads(records).values()}
 meshes.update({q['url']:b64(site/q['url']) for q in json.loads(holeData)['blanks'].values()})
 raw['./work.js']=raw['./work.js'].replace("items=await(await fetch('models/parts.json')).json();","items=globalThis.hoyoParts;")
 raw['./geometry.js']=raw['./geometry.js'].replace('const r=await fetch(spec.url);',"const str=atob(globalThis.hoyoMeshes[spec.url]),buf=new Uint8Array(str.length);for(let i=0;i<str.length;i++)buf[i]=str.charCodeAt(i);const r=new Response(buf);")
 script='<script id="licenses" type="text/plain">'+license.replace('</script','<\\/script')+'</script><script>'+read(v/'lucide.min.js').replace('</script','<\\/script')+'\n</script>\n'
 script+='<script>globalThis.hoyoParts='+records+';globalThis.hoyoCalibration='+holeData+';globalThis.hoyoMeshes='+lit(meshes)+';const code='+lit(raw)+';\n'
 script+="""const resolved={};
 for(const [id,src] of Object.entries(code)){
  let s=src;
  for(const [s0,s1] of Object.entries(resolved))for(const q of ["'",'"'])s=s.replaceAll(q+s0+q,q+s1+q);
  resolved[id]=URL.createObjectURL(new Blob([s],{type:'text/javascript'}));
 }
 import(resolved['./work.js']).catch(e=>{document.getElementById('busy').textContent='启动失败，请用最新版 Edge 或 Chrome 打开。';console.error(e)});
 </script>"""
 h=h.replace('</body>',script+'</body>');p=Path(sys.argv[1]) if len(sys.argv)>1 else Path('split27/离线打印工作台.html');p.parent.mkdir(exist_ok=True);p.write_text(h,encoding='utf-8')
 print('offline bytes',p.stat().st_size)
if __name__=='__main__':main()
