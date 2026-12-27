import {load} from './load.mjs';
import fs from 'node:fs';
import assert from 'node:assert/strict';
import {buildPlan,certify} from '../../atlas/site/print/splitCore.js';
import {output,guide,description} from '../../atlas/site/print/splitExport.js';
const d='split27/kits/',spec=JSON.parse(fs.readFileSync('atlas/site/print/models/parts.json'))['v8-back'];
fs.mkdirSync(d,{recursive:true});
for(const v of process.argv.slice(2)){
 const [n,head=59]=v.split('-').map(Number),size=[n,n,n===220?250:n];
 const plan=certify(buildPlan(load(),{size,margin:3,gap:.2,scale:head/59}),spec.cm3*1000);
 assert.deepEqual(description(plan),JSON.parse(fs.readFileSync('split27/examples/'+v+'/plan.json')));
 plan.settings={version:'v2.6',headCm:head,baseSTL:spec.stl,assembly:{name:'Four original slots',enabled:true,original:true,shape:'slot',nominalWidth:2.6,nominalLength:5.4},note:'原始槽位与实体等比。未调整锁孔，平台每侧 3 mm 余量。打印时保持 100%。'};
 const label=v+'_'+plan.parts.length+'片';
 fs.writeFileSync(d+label+'_装配单.html',guide(plan));
 for(const format of ['stl','3mf']){
  const {name,file}=await output(plan,'pack',format,0);
  fs.writeFileSync(d+name,new Uint8Array(await file.arrayBuffer()));
  console.log(v,name,file.size)
 }
}
