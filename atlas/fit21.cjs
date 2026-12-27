const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),{pathToFileURL}=require('url'),assert=require('assert');
(async()=>{
const tag=process.argv[2]||'draft',live=tag.includes('live'),offline=tag.includes('offline'),phone=tag.includes('phone'),quick=tag.includes('quick');
const dir=path.resolve('micro/exports');fs.mkdirSync(dir,{recursive:true});
const b=await chromium.launch({channel:'msedge',headless:true,args:['--disable-quic','--enable-webgl','--ignore-gpu-blocklist']});
const p=await b.newPage({acceptDownloads:true,viewport:phone?{width:375,height:840}:{width:1440,height:964}});
const errors=[];p.on('pageerror',e=>{errors.push(e.message);console.log('ERROR',e.message)});p.on('console',m=>{if(['error','warning'].includes(m.type()))console.log(m.type(),m.text().slice(0,150))});
const base=live?'https://deeps-touch.github.io/splat-atlas/print/':offline?pathToFileURL(path.resolve('v3next/离线打印工作台_装配孔.html')).href:'http://127.0.0.1:19282/print/';
const ge=s=>p.locator('#'+s).textContent(), click=s=>p.locator('#'+s).click(), tab=k=>p.locator('[data-tab="'+k+'"]').click();
const ok=async()=>{await p.waitForFunction(()=>document.querySelector('#busy').hidden&&!document.querySelector('#stl').disabled&&document.querySelector('#volume').textContent.includes('cm³'),null,{timeout:live?80000:25000});console.log('Ready',await ge('headHud'),await ge('holeStatus'),await ge('volume'))};
const dl=async (key,id,ext)=>{const d=p.waitForEvent('download',{timeout:75000});await click(key);const v=await d;const to=path.join(dir,tag+'-'+id+'.'+ext);await v.saveAs(to);console.log('OK',v.suggestedFilename(),fs.statSync(to).size)};
const shot=async(k)=>{await p.waitForTimeout(250);await p.screenshot({path:path.join(dir,tag+'-'+k+'.jpg'),quality:89})};
const save=async(id,both=true)=>{await ok();await tab('out');await dl('ticket',id,'zip');if(both){await dl('stl',id,'stl');await dl('mf',id,'3mf')}await tab('mounts')};
const fill=async obj=>p.evaluate(v=>{for(const [id,x] of Object.entries(v)){let el=document.getElementById(id);el.value=x;el.dispatchEvent(new Event(el.tagName==='SELECT'?'change':'input',{bubbles:true}))}},obj);
try{
 await p.goto(base+'?series=v4&part=back&cm=62&tab=mounts',{waitUntil:'domcontentloaded',timeout:80000});await ok();await shot('fixed');
 assert(await ge('holeStatus')==='5.40 × 2.60 mm');assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
 if(!phone)await save('fixed');
 await p.locator('[data-seat=B]').click();await shot('other');
 await click('allScaled');await ok();assert.equal(await ge('holeStatus'),'5.67 × 2.73 mm');
 if(!quick&&!phone)await save('scaled');
 await click('factory');await fill({cutLength:'5.6',cutWidth:'2.7',lengthAdd:'.15',widthAdd:'.2',pitchA:'20.1',edgeB:'8.35',pitchAddB:'-.13',dxA:'.25',dyA:'.3',dxB:'-.1',dyB:'.15'});
 await ok();assert.equal(await ge('holeStatus'),'5.75 × 2.90 mm');
 if(!quick&&!phone)await save('custom');
 await fill({pitchA:'2'});assert(await p.isDisabled('#stl'));assert(await p.isDisabled('#mf'));console.log('Invalid',await ge('drillNote'));await shot('invalid');
 await fill({pitchA:'20.1',cutShape:'circle'});await ok();assert.equal(await ge('holeStatus'),'2.90 × 2.90 mm');
 if(!quick&&!phone)await save('circle');
 await click('trialWithSlots');await ok();assert.equal(await p.inputValue('#part'),'strip');assert.equal(await ge('holeStatus'),'2.90 × 2.90 mm');
 if(!quick&&!phone)await save('strip');
 await fill({cutShape:'blank'});await ok();assert.equal(await ge('holeStatus'),'锁座留实');
 await tab('sizing');await click('holeShortcut');await click('factory');await ok();
 for(const head of [56,58.2,59.3,59,62]) {await fill({head});await ok();assert.equal(await ge('holeStatus'),'5.40 × 2.60 mm')}
 await tab('layers');await p.waitForFunction(()=>document.getElementById('area').textContent.includes('mm'));console.log('Slice',await ge('area'));await shot('slice');
 if(!quick&&!phone){
  await tab('sizing');await fill({series:'v1'});await ok();for(let s of ['mark','back','light','solid','strip']){await fill({part:s});await ok()}
  await fill({series:'v2'});await ok();for(let s of ['mark','back','balance','light','solid','strip']){await fill({part:s});await ok()}
 }
 assert.equal(errors.length,0);console.log('PASS '+tag)
}catch(e){console.log(e,await p.evaluate(()=>['busy','warning','drillNote','hardware'].map(x=>document.getElementById(x)?.textContent)));await shot('error');process.exitCode=1}finally{await b.close()}
})();
