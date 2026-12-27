"""Build a self-contained, file://-safe comparison app using local assets only."""
import base64,gzip,html,json,hashlib,sys
from pathlib import Path
D=Path(__file__).resolve().parent
site=D.parent/'atlas/site';vendor=site/'vendor';printdir=site/'print'
read=lambda p:p.read_text(encoding='utf-8-sig')
jsonread=lambda p:json.loads(read(p))
def lit(o):return json.dumps(o,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
def pack(p,checksum=None,length=None):
 data=p.read_bytes()
 if checksum:assert hashlib.sha256(data).hexdigest()==checksum
 if length:assert len(gzip.decompress(data))==length
 return base64.b64encode(data).decode('ascii')
names=dict(v12='首版原厚',v14='首版轻量',v16='复核原厚',v17='复核轻量',v18='均衡减薄',v20='凹刻字牌',v21='凸台精修',v22='字形精修')
parts={};blobs={}
models=jsonread(printdir/'models/parts.json')
for key,m in jsonread(D/'mesh_checks.json').items():
 part=models[m['verifiedModel']];assert part['stl']==m['stl']
 parts[key]=dict(name=key[:2]+'.'+key[-1],label=names[key],size=part['size'],cm3=part['cm3'])
 blobs[key]=pack(printdir/part['url'],m['modelHash'],16+12*(m['n']+m['faces']))
 blobs[key+'-shade']=pack(D/'shade'/(m['modelHash']+'.gz'),length=m['n'])
summary=jsonread(D/'maps/summary.json')
assert len(parts)==8 and len(summary)==56 and all('peakEye' in v for v in summary.values())
for k,r in summary.items():blobs[k]=pack(D/'maps'/(k+'.bin'),r['hash'],r['n']*2)
src=read(printdir/'viewport.js')
normals=src[src.index('function resinGeometry('):src.index('function groundMaterial(')].replace('return {geo, used, xyz:','return {geo, extra, used, xyz:')
assert 'geo, extra' in normals
code=read(D/'desk.js').replace('__NORMALS__',normals)
modules={'./three.core.min.js':read(vendor/'three.core.min.js'),'three':read(vendor/'three.module.min.js'),'./OrbitControls.js':read(vendor/'OrbitControls.js'),'app':code}
script='<script>globalThis.catalog='+lit(dict(parts=parts,summary=summary,blobs=blobs))+';\nconst modules='+lit(modules)+''';
globalThis.fail=function(e){
 const el=document.getElementById('busy');el.className='failure';el.hidden=false;
 el.textContent='无法显示。请用支持 WebGL 2 的新版 Edge 或 Chrome 打开。'+(e.message||'');console.error(e);
};
const resolved={};
for(const [k,text] of Object.entries(modules)){
 let source=text;
 for(const [id,url] of Object.entries(resolved))for(const q of ["'",'"'])source=source.replaceAll(q+id+q,q+url+q);
 resolved[k]=URL.createObjectURL(new Blob([source],{type:'text/javascript'}));
}
import(resolved.app).catch(fail);
</script>'''
out=D/'离线壳体对比.html'
out.write_text(read(D/'desk.html').replace('__THREE_LICENSE__',html.escape(read(vendor/'three-LICENSE.txt'))).replace('<!--BOOT-->',script),encoding='utf8')
print(out.name,out.stat().st_size)
