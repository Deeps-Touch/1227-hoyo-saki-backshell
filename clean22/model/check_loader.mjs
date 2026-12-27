// Node 24, no network or GPU. Uses the same loader modules as the website.
import {registerHooks} from 'node:module';
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const here=new URL('.',import.meta.url),root=new URL('../../',here),vendor=new URL('atlas/site/vendor/',root);
const asset=url=>readFileSync(url);
const allowed=new Set(['three.module.min.js','three.core.min.js','GLTFLoader.js','BufferGeometryUtils.js','SkeletonUtils.js']);
registerHooks({
 resolve(spec,ctx,next){
  if(spec==='three')return {url:new URL('three.module.min.js',vendor).href,shortCircuit:true};
  return next(spec,ctx)
 },
 load(url,ctx,next){
  if(url.startsWith(vendor.href)&&allowed.has(url.slice(vendor.href.length)))return {shortCircuit:true,format:'module',source:readFileSync(new URL(url),'utf8')};
  return next(url,ctx)
 }
});
globalThis.fetch=()=>{throw Error('External fetch is disabled')};
const {GLTFLoader}=await import(new URL('GLTFLoader.js',vendor));
const {REVISION}=await import('three');
const decode=async url=>{
 const blob=asset(url);
 const doc=await new GLTFLoader().parseAsync(blob.buffer.slice(blob.byteOffset,blob.byteOffset+blob.byteLength),'');
 const nodes=new Map();
 doc.scene.updateMatrixWorld(true);
 doc.scene.traverse(m=>{if(m.isMesh){assert(!nodes.has(m.name));nodes.set(m.name,m)}});
 return nodes;
};
const old=await decode(new URL('v3rev/views/studio.glb',root));
const ref=await decode(new URL('atlas/site/media/hoyo-backshell-v23/main.glb',root));
const updated=await decode(new URL('studio.glb',here));
assert.equal(old.size,41);assert.equal(updated.size,41);assert.equal(ref.size,1);
const signature=a=>createHash('sha256').update(Buffer.from(a.buffer,a.byteOffset,a.byteLength)).digest('hex');
function compareAttribute(m,n){
 assert.equal(m.count,n.count);assert.equal(m.itemSize,n.itemSize);
 assert.equal(m.normalized,n.normalized);assert.equal(m.array.constructor,n.array.constructor);
 assert.equal(signature(m.array),signature(n.array))
}
function same(left,right){
 const keys=Object.keys(left.geometry.attributes).sort();
 assert.deepEqual(keys,Object.keys(right.geometry.attributes).sort());
 for(const key of keys)compareAttribute(left.geometry.attributes[key],right.geometry.attributes[key]);
 compareAttribute(left.geometry.index,right.geometry.index);
 assert.deepEqual(left.matrixWorld.toArray(),right.matrixWorld.toArray());
 for(const k of ['name','roughness','metalness','vertexColors','opacity','transparent','side'])assert.equal(left.material[k],right.material[k]);
 assert.deepEqual(left.material.color.toArray(),right.material.color.toArray())
}
for(const [name,m] of updated)same(m,name==='Shell'?ref.get(name):old.get(name));
const shell=updated.get('Shell');
for(const k of ['position','normal'])compareAttribute(shell.geometry.attributes[k],old.get('Shell').geometry.attributes[k]);
compareAttribute(shell.geometry.index,old.get('Shell').geometry.index);
const color=shell.geometry.attributes.color;
assert.equal(color.array.constructor.name,'Uint16Array');assert.equal(color.normalized,true);
const showFittings=show=>{for(const node of updated.values())if(node.name!=='Shell'&&!/resin/i.test(node.material?.name))node.visible=show};
const visible=()=>Array.from(updated.values()).filter(o=>o.visible).length;
showFittings(false);const hidden=visible();assert.equal(hidden,1);assert(shell.visible);
showFittings(true);const restored=visible();assert.equal(restored,41);
const report={loader:'GLTFLoader',three_revision:REVISION,decoded_meshes:updated.size,unchanged_hardware:updated.size-1,shell_vertices:color.count,color_array:color.array.constructor.name,normalized:color.normalized,matched_v23_shell:true,visible_without_fittings:hidden,visible_with_fittings:restored};
writeFileSync(new URL('loader_audit.json',here),JSON.stringify(report,null,2)+'\n');console.log(report);
