const {chromium}=require('playwright'),assert=require('node:assert/strict');
const remote=process.argv.includes('live'),root=remote?'https://deeps-touch.github.io/splat-atlas/':'http://127.0.0.1:19282/';
(async()=>{
 const b=await chromium.launch({channel:'msedge',headless:true,args:['--disable-quic']});
 try{
 const ctx=await b.newContext({viewport:{width:1460,height:948}}),p=await ctx.newPage(),err=[];
 p.setDefaultTimeout(remote?75000:15000);
 p.on('console',m=>{if(m.type()==='error'||m.text().includes('未载入')||m.text().includes('加载失败'))console.log('console',m.text().slice(0,160))});
 p.on('pageerror',e=>{console.log(e.message.slice(0,130));err.push(e.message.slice(0,120))});
 p.on('response',r=>{if(r.status()>=400)console.log('HTTP',r.status(),r.url().split('?')[0].slice(-80))});
 const snap=async n=>{await p.waitForTimeout(700);await p.screenshot({path:'atlas/tests/'+(remote?'web-':'')+'review21-'+n+'.jpg',quality:89});console.log('PASS',n)};
 const wait=async (a,b,hm=false)=>{await p.waitForFunction(([a,b,hm])=>hm?document.querySelector('#host2')?.dataset.loaded===a+'-'+b:document.querySelector('#host0')?.dataset.loaded===a&&document.querySelector('#host1')?.dataset.loaded===b,[a,b,hm])};
 await p.goto(root+'#gallery',{waitUntil:'domcontentloaded'});
 const cards=p.locator('#cards .card[href*="hoyo-backshell-"]');
 await cards.first().waitFor();
 for(const [kind,version] of [['','21'],['model','21'],['splat','15'],['','21']]){
  await p.locator('[data-kind="'+kind+'"]').click();await p.waitForTimeout(100);
  const count=await p.locator('#cards .card').count(),label=await p.locator('[data-kind="'+kind+'"] span').textContent();
  assert.equal(count,Number(label));assert.equal(await cards.count(),1);assert((await cards.first().getAttribute('href')).includes('v'+version));
  console.log('Gallery',kind,count,await cards.first().textContent());
 }
 await p.click('#list');assert.equal(await cards.count(),1);await p.click('#grid');
 await p.fill('#search','v1.6');assert((await cards.first().getAttribute('href')).includes('v16'));await p.fill('#search','');
 await cards.first().scrollIntoViewIfNeeded();await snap('gallery');
 await cards.first().click();await p.locator('#lighting').waitFor();await snap('front');
 assert.equal(await p.locator('.versions button').count(),12);
 await p.click('[data-view="6"]');await p.waitForTimeout(750);await snap('crown');
 await p.click('#lighting');await snap('panel');
 await p.click('[data-paper=slate]');await p.click('[data-light=rim]');await snap('rim');await p.uncheck('.fittings input');await snap('bare');await p.click('[data-close]');
 await p.click('[data-view="3"]');await p.waitForTimeout(1100);await p.click('#lighting');await p.click('[data-light=rake]');await p.click('[data-paper=warm]');await snap('logo');
 await p.click('[data-close]');await p.click('#download');await snap('downloads');console.log('downloads',await p.locator('[download]').count());await p.keyboard.press('Escape');
 await p.click('#compareVersions');await wait('v20','v21');await snap('both');await p.click('#lighting');await p.click('[data-reset]');await p.click('[data-close]');await snap('reset');await p.getByRole('button',{name:'凸台',exact:true}).click();await p.waitForTimeout(600);await snap('crowncompare');
 await p.click('button[data-mode=heat]');await wait('v20','v21',true);assert.equal(await p.locator('#lighting').isVisible(),false);await snap('heat');
 await p.click('#peak');await snap('peak');await p.click('#home');await p.click('[data-pair="20,21"]');await snap('quick');
 await p.click('[data-mode=wipe]');await wait('v20','v21');await snap('wipe');
 await p.click('#print');await p.waitForFunction(()=>document.querySelector('#series')?.value==='v4');await p.waitForTimeout(1600);await snap('workbench');
 await p.goto(root+'#work/hoyo-backshell-v21?view=3');await p.locator('#lighting').waitFor();await snap('linked');
 await p.click('[data-version="hoyo-backshell-v20"]');await p.waitForFunction(()=>location.hash.includes('v20'));await p.locator('#movie').waitFor();await p.click('[data-version="hoyo-backshell-v21"]');await p.waitForFunction(()=>location.hash.includes('v21'));await p.click('#movie');await p.waitForFunction(()=>document.querySelector('#stage video')?.readyState>=2);await snap('preview');console.log('preview',await p.locator('#stage video').evaluate(v=>[v.duration,v.videoWidth,v.videoHeight]));
 console.log('Errors',err);assert.equal(err.length,0);
 }finally{await b.close()}
})().catch(e=>{console.log(e.message.slice(0,400));process.exitCode=1})
