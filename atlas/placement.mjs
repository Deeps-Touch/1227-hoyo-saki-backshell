import fs from 'fs';import zlib from 'zlib';import {orient} from './site/print/geometry.js';
globalThis.self=globalThis;let angles;
globalThis.postMessage=v=>{angles=v.angles};
await import('./site/print/worker.js');
const results=[];
for(const part of ['mark','back']){
 const data=zlib.gunzipSync(fs.readFileSync(new URL('./site/print/models/v2-'+part+'.bin',import.meta.url)));
 const raw=data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength);
 const P=new Float32Array(raw,16,data.readUInt32LE(4)*3);
 for(const cm of [59,62]){
 for(const [device,size] of Object.entries(part==='mark'?{'220':[220,220,250],saturn:[211.68,118.37,220],A1:[256,256,256]}:{A1:[256,256,256],K2Pro:[300,300,300],K2Plus:[350,350,350],Form4L:[353,196,350]})){
 const q={size,margin:3,scale:cm/59,rotate:[0,0,0]};
 await self.onmessage({data:{op:'auto',P,q}});
 const m=angles,ext=orient(P,q.scale,m),spare=ext.map((x,i)=>size[i]-6-x),fits=Math.min(...spare)>0;
 const r={part,cm,device,size,angles:m,ext,spare,fits};results.push(r);console.log(part,cm,device,m.join(','),ext.map(x=>x.toFixed(1)).join('x'),fits)
 }}}
fs.writeFileSync('v2/placement.json',JSON.stringify(results,null,2))
