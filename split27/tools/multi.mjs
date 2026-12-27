import {load} from './load.mjs';
import {buildPlan,laidOut,certify} from '../../atlas/site/print/splitCore.js';
import {stl} from '../../atlas/site/print/export.js';
import fs from 'node:fs';
const source=load(), write=async (file,q)=>fs.writeFileSync(file,new Uint8Array(await stl(q.P,q.I).arrayBuffer()));
for(const v of process.argv.slice(2)){
 const [n,cm=59]=v.split(String.fromCharCode(45)).map(Number),size=[n,n,n===220?250:n],d='split27/examples/'+v+'/';
 const a=certify(buildPlan(source,{size,scale:cm/59,margin:3,gap:.2},console.log),496178.0249768306);
 console.log(a.method,a.parts.map(q=>[q.name,...q.extents.map(v=>v.toFixed(1))]),a.joints.map(q=>[q.name,q.width,q.from,q.to]));
 for(const t of ['assembly','print'])fs.mkdirSync(d+t,{recursive:true});
 for(const q of [...a.parts,...a.joints]){
  await write(d+'assembly/'+q.name+'.stl',q);
  await write(d+'print/'+q.name+'.stl',laidOut(q));
 }
 fs.writeFileSync(d+'plan.json',JSON.stringify(a, (k,v)=>k==='P'||k==='I'?undefined:v,2))
}
