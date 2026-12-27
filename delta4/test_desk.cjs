const {chromium}=require('playwright'),{pathToFileURL}=require('url'),fs=require('fs'),assert=require('node:assert/strict');
const summary=JSON.parse(fs.readFileSync('maps/summary.json','utf8'));
(async()=>{const b=await chromium.launch({channel:'msedge',headless:true,args:['--disable-background-networking','--enable-unsafe-swiftshader']});
const ctx=await b.newContext({viewport:{width:1440,height:900},offline:true});
const pg=await ctx.newPage();pg.setDefaultTimeout(11000);const errors=[],network=[];
pg.on('request',req=>{if(/^https?:/.test(req.url()))network.push(req.url())});
pg.on('console',m=>{if(m.type()==='error')errors.push(m.text());if(m.type()!=='debug')console.log(m.text().slice(0,600))});
pg.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});
const $=x=>pg.locator(x),click=x=>$(x).click(),shot=async x=>{await pg.waitForTimeout(220);await pg.screenshot({path:'desk_'+x+'.png'})};
const ready=async()=>{await $('#busy').waitFor({state:'hidden',timeout:18000});await pg.waitForTimeout(35)};
try{
 await pg.goto(pathToFileURL(process.cwd()+'/离线壳体对比.html').href);
 await ready();await shot('first');
 assert.equal(await $('#reference').inputValue(),'v20');assert.equal(await $('#sample').inputValue(),'v21');
 assert.equal(await $('#sample option').count(),7);
 assert.equal(Object.keys(summary).length,42);
 await click('[data-camera=badge]'); await click('#paint');await shot('badge');
 await click('[data-camera=top]');await shot('top');await click('[data-camera=crown]');await shot('crown');
 await click('#paint');await click('[data-camera=inside]');
 const box=await $('#display').boundingBox(),hit=(x,y)=>pg.mouse.click(box.x+x*box.width,box.y+y*box.height);
 await pg.waitForTimeout(300);await hit(.725,.577);await $('#probe').waitFor({state:'visible'});assert.ok((await $('#sampleRead').textContent()).includes('mm'));console.log('sample',await $('#sampleRead').textContent());
 await click('#clear');await pg.locator('#probe').waitFor({state:'hidden'});assert.equal(await $('#probe').isVisible(),false);
 const snap=async()=>{await pg.waitForTimeout(160);return await $('#display').screenshot()};
 const pic1=await snap();
 await pg.mouse.move(box.x+box.width*.3,box.y+box.height*.5);
 await pg.mouse.down();await pg.mouse.move(box.x+box.width*.45,box.y+box.height*.6,{steps:8});await pg.mouse.up();
 const pic2=await snap();assert.equal(pic1.equals(pic2),false);
 await pg.mouse.wheel(0,-140);await pg.waitForTimeout(230);
 assert.notEqual(await $('#zoom').textContent(),'100%');
 await click('#reset');await pg.waitForTimeout(180);assert.equal(await $('#zoom').textContent(),'100%');
 await click('#guide');assert.equal(await $('#help').isVisible(),true);await click('#close');
 await $('#ceiling').selectOption('0.2');assert.ok((await $('#ticks').textContent()).includes('0.2 mm'));
 await $('#ceiling').selectOption('0');await click('[data-camera=inside]');
 console.log('orbit and zoom, reset, license, ceiling controls passed'); await click('[data-mode=wipe]');await click('#paint');
 let seam=await $('#seam').boundingBox();
 await pg.mouse.move(seam.x+seam.width/2,seam.y+seam.height/2);
 await pg.mouse.down();await pg.mouse.move(box.x+box.width*.33,box.y+box.height*.54,{steps:5});await pg.mouse.up();
 console.log('wipe',await $('#seam').getAttribute('aria-valuenow'));
 await shot('wipe');await click('#peak');await shot('peak');
 await click('[data-mode=pair]');await click('#reset');await click('#swap');await ready();
 await pg.setViewportSize({width:1280,height:720});await click('[data-camera=outside]');await shot('small');
 if(process.argv.includes('--all')){
  for(const [k,row] of Object.entries(summary)){
   const [a,b]=k.split('-');
   await $('#reference').selectOption(a);await ready();
   await $('#sample').selectOption(b);await ready();
   assert.equal(await $('#reference').inputValue(),a);assert.equal(await $('#sample').inputValue(),b);
   assert.equal(await $('#maximum').textContent(),row.max.toFixed(3));
   assert.equal(await $('#median').textContent(),row.median.toFixed(3));
   if(k==='v20-v21'||k==='v21-v20'){await click('#peak');await shot('peak_'+k);await click('[data-mode=pair]');await click('[data-camera=inside]')}assert.equal(await $('#p95').textContent(),row.p95.toFixed(3));
  }
  await click('#reset');await click('[data-camera=inside]');await shot('inside');
  await pg.setViewportSize({width:1024,height:768});await click('[data-mode=single]');await shot('solo');
 }
 console.log('offline',network.length,'errors',errors.length); fs.writeFileSync('desk_verified.json',JSON.stringify({engine:b.version(),network:network.length,errors:errors.length,allPairs:process.argv.includes('--all')?Object.keys(summary).length:0,bytes:fs.statSync('离线壳体对比.html').size,sha256:require('node:crypto').createHash('sha256').update(fs.readFileSync('离线壳体对比.html')).digest('hex')},null,2));
 assert.equal(network.length,0);assert.equal(errors.length,0);
} catch(e) {console.log(e.stack.slice(0,500));await shot('issue');process.exitCode=1}finally{await b.close()}
})()
