const {chromium}=require('playwright');
const assert=require('node:assert/strict'),http=require('http'),path=require('path'),fs=require('fs');
const root=path.resolve(__dirname,'../atlas/site');
const webCatalog=JSON.parse(fs.readFileSync(path.join(root,'catalog.json'),'utf8'));
const stage=!webCatalog.items.some(item=>item.id==='hoyo-backshell-v22');
if(stage) {
 const seed=webCatalog.items.find(item=>item.id==='hoyo-backshell-v21');
 webCatalog.items.push({...seed,id:'hoyo-backshell-v22',variant:'v2.2 字形精修版',src:'stage22.glb',recommended:true});
}
const server=http.createServer((req,res)=>{
 const file=decodeURIComponent(req.url.split('?')[0]);const f=path.resolve(root,'.'+(file==='/compare/'?'/compare/index.html':file));
 if(!f.startsWith(root+path.sep)) {res.writeHead(403);res.end();return}
 if(file==='/catalog.json'&&stage){res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify(webCatalog));return}
 const asset=file==='/stage22.glb'&&stage?path.resolve(__dirname,'../v3rev/views/back.glb'):f;
 if(!fs.existsSync(asset)){res.writeHead(404);res.end();return}
 res.writeHead(200,{'Content-Type':({'.js':'text/javascript','.json':'application/json','.css':'text/css','.html':'text/html;charset=utf-8','.svg':'image/svg+xml','.glb':'model/gltf-binary'})[path.extname(asset)]||'application/octet-stream','Content-Length':fs.statSync(asset).size});
 fs.createReadStream(asset).pipe(res);
});
const run=async()=>{
 await new Promise(ok=>server.listen(0,'127.0.0.1',ok));
 const origin='http://127.0.0.1:'+server.address().port;
 const b=await chromium.launch({channel:'msedge',headless:true,args:['--disable-background-networking','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
 try{
  const ctx=await b.newContext({viewport:{width:1440,height:920}});
  const p=await ctx.newPage(),errors=[];p.setDefaultTimeout(26000);
  p.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,110))});p.on('pageerror',e=>errors.push(e.message.slice(0,110)));
  await p.route('**/*',route=>{const u=route.request().url();if(/https?:/.test(u.slice(0,8))&&!u.startsWith(origin+'/')){errors.push('external request blocked');return route.abort()}return route.continue()});
  const wait=async(a,b,h=false)=>p.waitForFunction(([a,b,h])=>h?document.querySelector('#host2')?.dataset.loaded===a+'-'+b:document.querySelector('#host0')?.dataset.loaded===a&&document.querySelector('#host1')?.dataset.loaded===b,[a,b,h]);
  const picture=async name=>{await p.waitForTimeout(340);await p.screenshot({path:path.join(__dirname,'site_'+name+'.jpg'),quality:89})};
  const click=sel=>p.locator(sel).first().click();
  const layout=async()=>assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-document.documentElement.clientWidth),0);
  const heat=JSON.parse(fs.readFileSync(path.join(__dirname,'maps/summary.json'),'utf8'));
  await p.goto(origin+'/compare/?a=v21&b=v22');await wait('v21','v22');
  assert.equal(await p.locator('#a option').count(),13);
  assert.ok((await p.locator('#print').getAttribute('href')).includes('series=v5&part=back'));
  assert.equal(await p.locator('#presets button').nth(4).getAttribute('aria-pressed'),'true');
  await layout();await picture('split');
  await click('[data-mode="wipe"]');await p.locator('#curtain').focus();await p.keyboard.press('ArrowRight');assert.equal(await p.locator('#curtain').getAttribute('aria-valuenow'),'52');await picture('wipe');
  await click('button[data-mode="heat"]');await wait('v21','v22',true);
  await picture('heat');await click('#peak');await picture('peak');await click('#swap');await wait('v22','v21',true);
  assert.ok((await p.locator('#heatInfo').textContent()).includes('0.443 mm'));
  await p.setViewportSize({width:390,height:844});await click('[data-pair="21,22"]');await wait('v21','v22',true);await layout();await picture('mobile_heat');
  await click('button[data-mode="split"]');await wait('v21','v22');await layout();await picture('mobile_split');
  await p.setViewportSize({width:1370,height:875});await click('[data-pair="20,21"]');await wait('v20','v21');
  await click('[data-pair="21,22"]');await wait('v21','v22');await click('button[data-mode="heat"]');
  const pairs=Object.keys(heat).filter(k=>k.includes('v22'));
  for(const k of pairs){
   const [a,b]=k.split('-');
   await p.locator('#a').selectOption(a);await p.locator('#b').selectOption(b);
   await wait(a,b,true);
   const info=await p.locator('#heatInfo').textContent();
   assert.ok(info.includes(heat[k].max.toFixed(3)+' mm'),k);
   assert.ok(info.includes(heat[k].p95.toFixed(3)+' mm'),k);
   if(a==='v22'||b==='v22')assert.ok((await p.locator('#change').textContent()).includes('收低'));
  }
  assert.deepEqual(errors,[]);
  const result={engine:b.version(),catalog:stage?'isolated candidate':'local release',pairs,errors,viewports:[1440,390],modes:['split','wipe','heat']};
  console.log(result);fs.writeFileSync(path.join(__dirname,'web_verified.json'),JSON.stringify(result,null,2)+'\n');
 }finally{await b.close()}
};
run().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>{server.close();server.closeAllConnections?.()});
