import * as THREE from 'three';
import {OrbitControls} from './OrbitControls.js';
const {parts,summary,blobs}=globalThis.catalog;
const $=id=>document.getElementById(id),all=s=>[...document.querySelectorAll(s)];
const set=(id,v)=>$(id).textContent=v;
const vector=THREE.Vector3;
const stage=$('stage'), display=$('display');
const focus={badge:{target:[0,136,-26],eye:[0,44,-6],up:-1,zoom:4.86},top:{target:[0,-132,-32],eye:[-9,28,13],up:1,zoom:2.56},crown:{target:[0,-132,-58.5],eye:[-5,-54,-38],up:1,zoom:4.3}};
const cams={iso:[.95,-1.48,1.18],inside:[.09,-.26,1],outside:[.14,-.34,-1],side:[1,0,0]};
const center=new vector(0,0,-54),camera=new THREE.OrthographicCamera(-200,200,200,-200,.1,5000);
camera.up.set(0,0,1);
camera.position.set(0,-800,250);
const renderer=new THREE.WebGLRenderer({antialias:true,alpha:true,powerPreference:'high-performance'});
renderer.setPixelRatio(Math.min(2,devicePixelRatio));renderer.autoClear=false;
const canvas=renderer.domElement;
canvas.setAttribute('aria-label','拖动旋转，右键平移，单击 B 壳读取距离');
display.append(canvas);
const controls=new OrbitControls(camera,canvas);
controls.screenSpacePanning=true;
controls.rotateSpeed=.66;controls.zoomSpeed=.9;controls.minZoom=.5;controls.maxZoom=20;
controls.target.copy(center);controls.update();
const scene=new THREE.Scene(),raycaster=new THREE.Raycaster();
const vertexShader=[
 'attribute float shade;attribute float distanceMM;',
 'varying vec3 N;varying float occl;varying float dist;',
 'void main(){N=normalMatrix*normal;occl=shade;dist=distanceMM;',
 'gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}'
].join('\n');
const fragmentShader=[
 'uniform float heat,lim,second;varying vec3 N;varying float occl;varying float dist;',
 'vec3 ramp(float v){',
 'vec3 a=vec3(37.,100.,129.),b=vec3(42.,165.,157.),c=vec3(183.,217.,120.),d=vec3(248.,176.,68.),e=vec3(191.,61.,53.);',
 'float t=clamp(v,0.,1.)*4.;return (t<1.?mix(a,b,t):(t<2.?mix(b,c,t-1.):(t<3.?mix(c,d,t-2.):mix(d,e,t-3.))))/255.;}',
 'void main(){vec3 n=normalize(N);',
 'float L=max(dot(n,normalize(vec3(-.65,.76,.73))),0.);',
 'float F=max(dot(n,normalize(vec3(.76,.08,.58))),0.);',
 'float R=max(dot(n,normalize(vec3(.47,.92,-.5))),0.);',
 'float edge=pow(1.-clamp(n.z,0.,1.),3.);',
 'float spec=pow(max(0.,dot(n,normalize(vec3(-.36,.43,1.)))),20.);',
 'vec3 albedo=mix(vec3(1.,.796,.692),vec3(.78,.881,.835),second);',
 'float soft=(.62+.375*L+.12*F+.25*R)*(.57+.43*occl);',
 'vec3 satin=albedo*soft+vec3(.08*spec+.11*edge)*occl;',
 'vec3 tint=ramp(dist/lim)*(.88+.12*L+.05*F)*(.77+.23*occl)+.07*edge;',
 'gl_FragColor=vec4(mix(satin,tint,heat),1.);}'
].join('\n');
// Sharp borders require split normals, while scalar attributes follow the
// exact original vertex index even on duplicate shading corners.
__NORMALS__
function create(raw,ao) {
 const h=new Uint32Array(raw,0,4), n=h[1],nf=h[2];
 if(h[0]!==0x3147494b||raw.byteLength!==16+12*(n+nf)||ao.byteLength!==n)throw Error('模型数据长度不符');
 const p=new Float32Array(raw,16,n*3),f=new Uint32Array(raw,16+12*n,nf*3);
 const {geo,extra}=resinGeometry(p,f),count=geo.attributes.position.count;
 function extend(src,target) {target.set(src);for(const {i,j} of extra)target[j]=src[i];}
 const shade=new Uint8Array(count);extend(new Uint8Array(ao),shade);
 geo.setAttribute('shade',new THREE.BufferAttribute(shade,1,true));
 geo.setAttribute('distanceMM',new THREE.BufferAttribute(new Float32Array(count),1));
 geo.computeBoundingSphere();
 const uniforms={heat:{value:0},lim:{value:1},second:{value:0}};
 const material=new THREE.ShaderMaterial({uniforms,vertexShader,fragmentShader});
 const mesh=new THREE.Mesh(geo,material);
 return {p,n,mesh,uniforms,setField(raw){
   const src=new Uint16Array(raw);
   if(src.length!==n)throw Error('热图与对比壳不匹配');
   const attr=geo.attributes.distanceMM;
   extend(Float32Array.from(src,x=>x*.001),attr.array);attr.needsUpdate=true;
 }};
}
const cache=new Map();
async function unpack(key){
 const bin=atob(blobs[key]), bytes=new Uint8Array(bin.length);
 for(let i=0;i<bin.length;++i)bytes[i]=bin.charCodeAt(i);
 return await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}
function geometry(id){
 if(!cache.has(id))cache.set(id,Promise.all([unpack(id),unpack(id+'-shade')]).then(([x,y])=>create(x,y)));
 return cache.get(id);
}
let records=null,mode='pair',split=.5,measure=null,request=0,w=1,h=1,frame=0;
const active=(which,value)=>all('[data-'+which+']').forEach(b=>b.setAttribute('aria-pressed',b.dataset[which]===value));
function setCamera(id){
 const x=focus[id];
 camera.up.set(0,0,x?.up||1);
 if(x){controls.target.fromArray(x.target);camera.position.fromArray(x.eye)}
 else {controls.target.copy(center);camera.position.fromArray(cams[id]).normalize().multiplyScalar(900).add(center)}
 camera.zoom=x?.zoom||1;camera.updateProjectionMatrix();controls.update();active('camera',id);schedule();
}
function setMode(next) {
 mode=next;stage.className=next;
 active('mode',mode);
 if(next==='single')$('paint').checked=true;
 $('seam').tabIndex=mode==='wipe'?0:-1;
 $('seam').style.left=(mode==='wipe'?split*100:50)+'%';
 set('hint',mode==='wipe'?'拖动分界线，单击右侧 B 壳读取差异':'单击 B 壳表面读取局部差异');
 updateLegend();resize();
}
function resize(){
 w=display.clientWidth;h=display.clientHeight;
 if(w<2||h<2)return;
 renderer.setSize(w,h,false);
 const ratio=(mode==='pair'?w/2:w)/h;
 const span=Math.max(348/ratio,362/(Math.max(0.66,(h-85)/h)));
 camera.top=span/2;camera.bottom=-span/2;
 camera.left=-span*ratio/2;camera.right=-camera.left;
 camera.updateProjectionMatrix();schedule();
}
function updateLegend(){
 if(!records)return;
 const heat=$('paint').checked,raw=+$('ceiling').value;
 const mx=records.row.max;
 const limit=raw||(mx<.23?.2:mx<.6?.5:mx<1.1?1:mx<2.1?2:4);
 records.B.uniforms.heat.value=heat?1:0;records.B.uniforms.lim.value=limit;
 $('legend').hidden=!heat;
 $('ticks').innerHTML=[0,1,2,3,4].map(i=>'<span>'+Number((limit*i/4).toFixed(3))+(i===4?' mm':'')+'</span>').join('');
 schedule();
}
function projectProbe(){
 const node=$('probe');
 node.hidden=true;
 if(!measure)return;
 const v=measure.p.clone().project(camera),px=(v.x+1)/2;
 const x=(mode==='pair'?(1+px)/2:px)*w,y=(1-v.y)*h/2;
 if(px<0||px>1||y<0||y>h||mode==='wipe'&&x<split*w)return;
 node.style.left=x+'px';node.style.top=y+'px';node.classList.toggle('flip',x>w-158);
 node.firstElementChild.textContent=(measure.peak?'最大值 ':'约 ')+measure.mm.toFixed(3)+' mm';
 node.hidden=false;
}
function render(){
 frame=0;
 if(!records)return;
 renderer.setScissorTest(false);renderer.clear();renderer.setScissorTest(true);
 const mid=mode==='pair'?Math.round(w/2):mode==='single'?0:Math.round(w*split);
 function pass(model,x,d) {
  if(d<=0)return;
  renderer.setViewport(mode==='pair'?x:0,0,mode==='pair'?d:w,h);
  renderer.setScissor(x,0,d,h);
  scene.add(model.mesh);renderer.render(scene,camera);scene.remove(model.mesh);
 }
 pass(records.A,0,mid);pass(records.B,mid,w-mid);
 renderer.setScissorTest(false);projectProbe();set('zoom',Math.round(camera.zoom*100)+'%');
}
function schedule(){if(!frame)frame=requestAnimationFrame(render)}
function marker(next){
 measure=next;
 const read=$('sampleRead');read.hidden=!next;
 if(next)read.textContent=(next.peak?'峰值顶点 ':'局部插值约 ')+next.mm.toFixed(3)+' mm　·　标记可透过壳壁显示';
 schedule();
}
function maximum(){
 if(!records)return;
 const i=records.row.peakVertex,p=new vector().fromArray(records.B.p,i*3);
 setMode('single');
 const n=new vector().fromBufferAttribute(records.B.mesh.geometry.attributes.normal,i).normalize();
 if(Math.abs(n.z)>.995)n.y+=.13;
 const pos=records.row.peakEye;
 controls.target.copy(p);camera.up.set(0,0,1);
 if(pos)camera.position.set(-1000*pos[0],-1000*pos[1],1000*pos[2]-48);
 else camera.position.copy(n).multiplyScalar(900).add(p);
 camera.zoom=3.25;camera.updateProjectionMatrix();controls.update();active('camera','');
 marker({p,mm:records.row.max,peak:true});
}
function sample(e){
 if(!records)return;
 const {left,top}=canvas.getBoundingClientRect();
 let x=(e.clientX-left)/w,y=(e.clientY-top)/h;
 if((mode==='pair'&&x<.5)||(mode==='wipe'&&x<split))return;
 if(mode==='pair')x=x*2-1;
 raycaster.setFromCamera({x:x*2-1,y:1-y*2},camera);
 const shell=records.B.mesh,hit=raycaster.intersectObject(shell,false)[0];
 if(!hit){marker(null);return}
 const {a,b,c}=hit.face,attr=shell.geometry.attributes.distanceMM;
 const xyz=shell.geometry.attributes.position;
 const vert=i=>new vector().fromBufferAttribute(xyz,i);
 const weights=THREE.Triangle.getBarycoord(hit.point,vert(a),vert(b),vert(c),new vector());
 if(!weights)return;
 const mm=weights.x*attr.getX(a)+weights.y*attr.getX(b)+weights.z*attr.getX(c);
 marker({mm,p:hit.point});
}
function detail(k,id){
 const item=parts[id];
 $('label'+k).innerHTML=item.name+' <small>'+item.label+'</small>';
 set('size'+k,item.size.map(x=>x.toFixed(1)).join(' × ')+' mm');
}
async function change(origin=''){
 const seq=++request;
 let a=$('reference').value,b=$('sample').value;
 if(a===b){
   if(origin==='reference')b=$('sample').value=records?.a||Object.keys(parts).find(x=>x!==a);
   else a=$('reference').value=records?.b||Object.keys(parts).find(x=>x!==b);
   if(a===b)b=$('sample').value=Object.keys(parts).find(x=>x!==a);
 }
 const code=a+'-'+b,row=summary[code];
 $('busy').hidden=false;marker(null);
 try{
  const [A,B,map]=await Promise.all([geometry(a),geometry(b),unpack(code)]);
  if(seq!==request)return;
  if(row.n!==B.n)throw Error('顶点数量不符');
  B.setField(map);
  records={a,b,A,B,row};
  A.uniforms.second.value=0;A.uniforms.heat.value=0;B.uniforms.second.value=1;
  detail('A',a);detail('B',b);
  set('direction',parts[b].name+' → '+parts[a].name);
  set('median',row.median.toFixed(3));set('p95',row.p95.toFixed(3));set('maximum',row.max.toFixed(3));
  set('percent',row.areaOver05mmPct.toFixed(2)+'%');
  const diff=parts[b].cm3-parts[a].cm3;
  set('volume',(diff>0?'+':'')+diff.toFixed(2)+' cm³');
  $('busy').hidden=true;updateLegend();render();
 }catch(e){if(seq===request)fail(e)}
}
for(const id of ['reference','sample']){
 const selector=$(id);
 for(const [k,m] of Object.entries(parts))selector.add(new Option(m.name+'　'+m.label+(k==='v21'?' ★':''),k));
 selector.value=id==='reference'?'v20':'v21';
 selector.onchange=()=>change(id);
}
$('swap').onclick=()=>{
 const prev=$('sample').value;$('sample').value=$('reference').value;$('reference').value=prev;change();
};
$('guide').onclick=()=>$('help').showModal();$('close').onclick=()=>$('help').close();
$('peak').onclick=maximum;$('clear').onclick=()=>marker(null);
$('ceiling').onchange=updateLegend;
$('paint').onchange=()=>{if(mode==='single'&&!$('paint').checked)setMode('pair');else updateLegend()};
for(const b of all('[data-mode]'))b.onclick=()=>setMode(b.dataset.mode);
for(const b of all('[data-camera]'))b.onclick=()=>setCamera(b.dataset.camera);
$('reset').onclick=()=>{setCamera('iso');moveSplit(.5);marker(null)};
for(const [id,m] of [['minus',.8],['plus',1.25]])$(id).onclick=()=>{
 camera.zoom=THREE.MathUtils.clamp(camera.zoom*m,controls.minZoom,controls.maxZoom);
 camera.updateProjectionMatrix();controls.update();schedule();
};
function moveSplit(v){
 split=THREE.MathUtils.clamp(v,.01,.99);
 $('seam').style.left=(mode==='wipe'?split*100:50)+'%';
 $('seam').setAttribute('aria-valuenow',Math.round(split*100));schedule();
}
const seam=$('seam');
seam.onpointerdown=e=>{if(mode==='wipe'){seam.setPointerCapture(e.pointerId);e.preventDefault()}};
seam.onpointermove=e=>{if(seam.hasPointerCapture(e.pointerId))moveSplit((e.clientX-display.getBoundingClientRect().left)/w)};
seam.ondblclick=()=>moveSplit(.5);
seam.onkeydown=e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){moveSplit(split+(e.key==='ArrowLeft'?-.025:.025));e.preventDefault()}};
let down=null;
canvas.addEventListener('pointerdown',e=>down=e.button===0&&e.isPrimary?[e.clientX,e.clientY]:null);
canvas.addEventListener('pointermove',e=>{if(down&&Math.hypot(e.clientX-down[0],e.clientY-down[1])>5){down=null;active('camera','')}});
canvas.addEventListener('pointerup',e=>{if(down)sample(e);down=null});
canvas.addEventListener('pointercancel',()=>down=null);
canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();fail(Error('显卡上下文中断，请刷新本地页面'))});
controls.addEventListener('change',schedule);
new ResizeObserver(resize).observe(display);
setCamera('inside');resize();change();
