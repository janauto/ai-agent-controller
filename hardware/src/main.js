import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { createReferenceProduct } from '../../prototype/src/reference-product.js';
import { parts, pins, sources, sourceLink, modes, batteryEstimate, bomTotal, feedbackStates, feedbackFor } from './data.js';

const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const state={selected:'mcu',view:'xray',mode:'hybrid',feedback:'connected'};
let scene,camera,renderer,controls,product,internals,resizeObserver;
let framePending=false,pointerDown=null,toastTimer,printing=false;
const partGroups=new Map(),hotspots=new Map(),pickables=[];
const keyParts=['mcu','imu','mic','keys','haptic','battery','antenna','led','reset'];
const baseMaterials=new Map();
const mm=v=>new THREE.Vector3(...v);

$('#component-buttons').innerHTML=parts.map(p=>`<button data-part="${p.id}" title="${p.name}" aria-label="${p.no} ${p.name}" aria-pressed="false">${p.no}</button>`).join('');
function choosePart(id,scroll=false){
 const p=parts.find(p=>p.id===id);if(!p)return;
 state.selected=id;
 $$('[data-part]').forEach(b=>{b.classList.toggle('active',b.dataset.part===id);b.setAttribute('aria-pressed',String(b.dataset.part===id));});
 $('#component-detail').innerHTML=`<div class="part-kicker"><span class="part-number">${p.no}</span><span class="part-status">${p.status}</span></div><h3>${p.name}</h3><p class="part-model">${p.model}</p><dl class="part-spec"><dt>参数</dt><dd>${p.spec}</dd><dt>尺寸</dt><dd>${p.size}</dd><dt>电源</dt><dd>${p.rail}</dd></dl><p class="part-why">${p.why}</p><p class="part-risk">${p.risk}</p><details><summary>空间安排与替代方向</summary><p>${p.layout}</p><p>${p.alternative}</p></details><div class="part-source">${p.source?sourceLink(p.source):'<span>工程假设 / 待供应商与结构确认</span>'}${id==='haptic'?' · '+sourceLink('lra','电机资料 ↗'):''}</div>`;
 for(const [pid,g] of partGroups){g.traverse(o=>{if(o.isMesh&&o.material.emissive){o.material.emissive.set(parts.find(p=>p.id===pid).color);o.material.emissiveIntensity=pid===id?.32:0;}});}
 for(const [pid,b] of hotspots){b.classList.toggle('active',pid===id);b.setAttribute('aria-pressed',String(pid===id));}
 requestFrame();
 if(scroll)$('#overview').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
}
$('#component-buttons').addEventListener('click',e=>{const b=e.target.closest('[data-part]');if(b)choosePart(b.dataset.part);});
function currency(x){return Number.isInteger(x)?String(x):x.toFixed(1);}
function filteredParts(){const q=$('#part-search').value.trim().toLowerCase();return parts.filter(p=>`${p.name} ${p.model} ${p.bus} ${p.group} ${p.spec}`.toLowerCase().includes(q));}
function renderBOM(){
 const total=bomTotal();$('#bom-total').textContent=`¥${Math.round(total[0])}–${Math.round(total[1])}`;
 const list=filteredParts();$('#bom-body').innerHTML=list.map(p=>`<tr data-bom="${p.id}" tabindex="0" aria-label="查看 ${p.name} 选型详情"><td><div class="table-part"><span>${p.no}</span><strong>${p.name}</strong></div></td><td>${p.model}</td><td>${p.bus}<br><span style="color:var(--muted)">${p.rail}</span></td><td>${p.qty}</td><td>¥${currency(p.cost[0])}–${currency(p.cost[1])}</td><td><span class="table-tag ${p.status==='首版推荐'?'':'pending'}">${p.status}</span></td></tr>`).join('');
 $('#bom-empty').hidden=!!list.length;
}
$('#part-search').addEventListener('input',renderBOM);
$('#feedback-buttons').innerHTML=Object.entries(feedbackStates).map(([id,f])=>`<button data-feedback="${id}" aria-pressed="false">${f.label}</button>`).join('');
function showFeedback(id){
 state.feedback=id;const busy=$('#feedback-busy').checked;
 const f=feedbackFor(id,{recording:busy});
 const panel=$('#feedback-simulator');panel.dataset.event=id;panel.dataset.effect=f.effect;panel.style.setProperty('--feedback-color',f.color);
 $('#feedback-title').textContent=f.label;$('#feedback-light').textContent=f.light;$('#feedback-motor').textContent=f.motor;$('#feedback-note').textContent=f.note;
 $$('[data-feedback]').forEach(b=>{b.classList.toggle('active',b.dataset.feedback===id);b.setAttribute('aria-pressed',String(b.dataset.feedback===id));});
 // Restart the short preview when the same event is selected again.
 panel.getAnimations({subtree:true}).forEach(a=>{a.cancel();a.play();});
}
$('#feedback-buttons').addEventListener('click',e=>{const b=e.target.closest('[data-feedback]');if(b)showFeedback(b.dataset.feedback);});
$('#feedback-busy').addEventListener('change',()=>showFeedback(state.feedback));
$$('[data-inspect]').forEach(b=>b.addEventListener('click',()=>choosePart(b.dataset.inspect,true)));
showFeedback('connected');
$('#bom-body').addEventListener('click',e=>{const row=e.target.closest('[data-bom]');if(row)choosePart(row.dataset.bom,true);});
$('#bom-body').addEventListener('keydown',e=>{if(['Enter',' '].includes(e.key)){const row=e.target.closest('[data-bom]');if(row){e.preventDefault();choosePart(row.dataset.bom,true);}}});
function toast(message){$('#toast').textContent=message;$('#toast').classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#toast').classList.remove('show'),2600);}
$('#export-bom').addEventListener('click',()=>{
 const quote=v=>'"'+String(v).replaceAll('"','""')+'"';
 const rows=[['功能','型号','数量','接口','供电','状态','单价估算下限CNY','单价估算上限CNY','价格口径','选型依据','限制与验证'],...filteredParts().map(p=>[p.name,p.model,p.qty,p.bus,p.rail,p.status,...p.cost,'工程假设；100–500台；非报价；未核库存交期',p.source?sources.find(s=>s.id===p.source).url:'工程假设 / 待确认',p.risk])];
 const blob=new Blob(['\uFEFF'+rows.map(r=>r.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='AI键盘-ESP32S3-选型清单.csv';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);toast('已导出当前筛选的选型清单');
});
$('#pin-body').innerHTML=pins.map(p=>`<tr>${p.map(v=>`<td>${v}</td>`).join('')}</tr>`).join('');
$('#sources').innerHTML=sources.map((s,i)=>`<div class="source"><span>${String(i+1).padStart(2,'0')}</span><div><a href="${s.url}" target="_blank" rel="noopener noreferrer">${s.name} ↗</a><small>${s.note}</small></div></div>`).join('');
function setMode(mode){
 state.mode=mode;$('#power-mode').value=mode;
 $$('[data-mode]').forEach(b=>{b.classList.toggle('active',b.dataset.mode===mode);b.setAttribute('aria-pressed',String(b.dataset.mode===mode));});
 const m=modes[mode];$('#connection-view').innerHTML=`<div class="mode-summary"><strong>${m.label}</strong><p>${m.summary}</p></div><div class="signal-flow">${m.path.map((text,i)=>`<div class="signal-node"><small>${['INPUT','TRANSPORT','HOST'][i]}</small>${text}</div>${i<2?'<span class="signal-arrow">→</span>':''}`).join('')}</div><p class="mode-detail">${m.detail}</p>`;
 updatePower();
}
$$('[data-mode]').forEach(b=>b.addEventListener('click',()=>setMode(b.dataset.mode)));
$('#power-mode').addEventListener('change',e=>setMode(e.target.value));
function updatePower(){
 const capacity=Number($('#capacity').value),share=Number($('#voice-share').value)/100;
 $('#capacity-out').textContent=`${capacity} mAh`;$('#voice-out').textContent=`${Math.round(share*100)}%`;
 const v=batteryEstimate(capacity,share,state.mode);
 $('#capacity').disabled=state.mode==='usb';$('#voice-share').disabled=state.mode==='usb';
 $('#runtime').textContent=v?v.hours.toFixed(1):'USB';$('#runtime-unit').textContent=v?'小时':'外部供电';
 $('#runtime-range').textContent=v?`负载 ±25%：约 ${(v.hours/1.25).toFixed(1)}–${(v.hours/.75).toFixed(1)} 小时`:'电池可补充瞬态负载；不将有线模式折算成续航';
 $('#current-out').textContent=v?`${v.current.toFixed(0)} mA`:'不适用';$('#energy-out').textContent=v?`${v.wh.toFixed(2)} Wh`:'不适用';
 $('#duty-bar').hidden=!v;$('#duty-bar i:first-child').style.width=`${(1-share)*100}%`;$('#duty-bar i:last-child').style.width=`${share*100}%`;
 $('#power-assumption').textContent=v?`指向 ${Math.round((1-share)*100)}% / 语音 ${Math.round(share*100)}% · 可用容量 85% · 效率 90% · 未实测`:'USB 输入限流受枚举结果控制；工作中充电时间会延长。';
}
$('#capacity').addEventListener('input',updatePower);$('#voice-share').addEventListener('input',updatePower);
const dialog=$('#reference-dialog');
for(const selector of ['#reference-open','#reference-open-bottom'])$(selector).addEventListener('click',()=>dialog.showModal());
$('#reference-close').addEventListener('click',()=>dialog.close());
dialog.addEventListener('click',e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();}});
const beforePrintOpen=[];
function preparePrint(){printing=true;for(const d of $$('details.technical')){beforePrintOpen.push([d,d.open]);d.open=true;}if(renderer){resize();renderer.render(scene,camera);}}
window.addEventListener('beforeprint',preparePrint);window.addEventListener('afterprint',()=>{printing=false;for(const [d,on]of beforePrintOpen)d.open=on;beforePrintOpen.length=0;requestFrame();});
$('#print').addEventListener('click',()=>window.print());
const navObserver=new IntersectionObserver(entries=>{for(const e of entries){if(e.isIntersecting){$$('.rail nav a').forEach(a=>a.classList.toggle('active',a.hash===`#${e.target.id}`));}}},{rootMargin:'-8% 0px -72% 0px',threshold:0});
$$('main>section').forEach(s=>navObserver.observe(s));

function box(parent,size,position,color,name=''){const m=new THREE.Mesh(new THREE.BoxGeometry(...size),new THREE.MeshStandardMaterial({color,roughness:.5,metalness:color==='#bec4bb'?.65:.1}));m.position.set(...position);m.name=name;m.castShadow=true;m.receiveShadow=true;parent.add(m);return m;}
function cylinder(parent,r,h,position,color){const m=new THREE.Mesh(new THREE.CylinderGeometry(r,r,h,48),new THREE.MeshStandardMaterial({color,roughness:.4,metalness:.5}));m.rotation.x=Math.PI/2;m.position.set(...position);m.castShadow=true;parent.add(m);return m;}
function wire(points,color,r=.35){const c=new THREE.CatmullRomCurve3(points.map(mm));const mesh=new THREE.Mesh(new THREE.TubeGeometry(c,28,r,6,false),new THREE.MeshStandardMaterial({color,roughness:.7}));internals.add(mesh);mesh.userData.wire=true;return mesh;}
function label(parent,text,position,width=20,height=8,color='#c6e6c8'){
 const canvas=document.createElement('canvas');canvas.width=512;canvas.height=128;const ctx=canvas.getContext('2d');ctx.fillStyle=color;ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='500 32px monospace';text.split('\n').forEach((t,i,a)=>ctx.fillText(t,256,64+(i-(a.length-1)/2)*40));
 const texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace;
 const mesh=new THREE.Mesh(new THREE.PlaneGeometry(width,height),new THREE.MeshBasicMaterial({map:texture,transparent:true,depthWrite:false,side:THREE.DoubleSide}));mesh.position.set(...position);parent.add(mesh);return mesh;
}
function part(id,position,explode){const g=new THREE.Group();g.position.set(...position);g.userData.base=mm(position);g.userData.explode=mm(explode);g.userData.partId=id;internals.add(g);partGroups.set(id,g);return g;}
function hardware(){
 internals=new THREE.Group();scene.add(internals);
 const pcb=part('pcb',[0,77,-7],[-26,0,-7]);box(pcb,[24,42,1],[0,0,0],'#275e50');for(let i=0;i<6;i++){box(pcb,[.4,14+i*3,.1],[-9+i*3,0,.58],'#78a06c');}label(pcb,'AI KEY / R02',[0,-17,.65],21,4);
 const mcu=part('mcu',[0,86,-4.9],[-24,8,8]);box(mcu,[18,19.2,1.2],[0,0,0],'#24584c');box(mcu,[15.8,14.6,2],[0,1.1,1.2],'#bec4bb');label(mcu,'ESP32-S3\nN16R8',[0,1.1,2.22],14,7,'#4b5e56');for(let i=0;i<8;i++){box(mcu,[1,.7,.3],[-8.8,-7+i*2,.7],'#c7af69');box(mcu,[1,.7,.3],[8.8,-7+i*2,.7],'#c7af69');}
 const imu=part('imu',[0,73.5,-5.8],[-25,0,13]);box(imu,[2.5,3,.83],[0,0,0],'#d37c47');box(imu,[7,8,.18],[0,0,-.52],'#396d53');label(imu,'6 AXIS',[0,-5,0],12,3,'#628669');
 const mic=part('mic',[-10,105.8,-2],[-22,14,8]);box(mic,[7,.8,7],[0,-1,0],'#397b72');box(mic,[4,1.2,3],[0,0,0],'#c2ad79');const acousticPort=cylinder(mic,.45,.1,[0,.65,0],'#283c39');acousticPort.rotation.x=0;
 const keys=part('keys',[0,0,0],[0,20,16]);
 for(const id of ['left','right','voice','draw']){
  const anchor=product.anchors[id],normal=product.normals[id],keyBoard=new THREE.Group();keys.add(keyBoard);
  keyBoard.position.copy(anchor).addScaledVector(normal,-6.3);keyBoard.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),normal);
  box(keyBoard,[9,.8,9],[0,0,0],'#487668');box(keyBoard,[5.2,1.5,5.2],[0,1.15,0],'#b4ad86');box(keyBoard,[2,.5,2],[0,2.15,0],'#3e4942');
 }
 const haptic=part('haptic',[10,18,-12],[24,-2,3]);cylinder(haptic,5,3.7,[0,0,0],'#bdc4b6');label(haptic,'LRA',[0,0,1.9],7,3,'#617563');
 const battery=part('battery',[0,31,-2],[26,-4,11]);box(battery,[20,40,6],[0,0,0],'#b7bcb1');box(battery,[20.4,3,6.2],[0,18.5,0],'#cbab50');box(battery,[18,33,.12],[0,-1,3.1],'#e0e0ca');label(battery,'Li-Po 1S\nCAPACITY TBD',[0,0,3.22],17,9,'#657059');label(battery,'PLACEHOLDER',[0,-13,3.23],18,3,'#8e986d');
 for(const [id,pos,dims]of[['charger',[-6,61,-5],[3,3,.9]],['reg',[4,61,-5],[3,2,.9]],['gauge',[-6,68,-5],[2,2,.8]]]){const g=part(id,pos,[-23,-6,11]);box(g,dims,[0,0,0],parts.find(p=>p.id===id).color);}
 const reg=partGroups.get('reg');box(reg,[4,4,2],[5,0,0],'#777e6b');
 const usb=part('usb',[0,4,1],[0,-18,6]);box(usb,[16,1,10],[0,0,0],'#346c5d');box(usb,[8.94,7.35,3.16],[0,-.3,0],'#bec4bb');
 const antenna=part('antenna',[-42,79,-1],[-12,9,0]);box(antenna,[7,47,.1],[0,0,0],'#c29a46');for(let i=0;i<4;i++){box(antenna,[3.6,.8,.15],[0,-15+i*8,.13],'#795c31');}label(antenna,'RF',[0,-1,.22],5,3,'#4d563d');
 const led=part('led',[0,101,20.5],[0,15,18]);box(led,[10,1.1,1],[0,0,0],'#5ebca7');
 const reset=part('reset',[-10,4,-9],[-22,-17,-5]);box(reset,[7,.8,7],[0,1,0],'#346c5d');box(reset,[5.2,1.5,5.2],[0,-.2,0],'#b4ad86');box(reset,[1,2,1],[0,-1.8,0],'#926f48');label(reset,'RESET',[0,-5,4],12,3,'#8d7657');
 wire([[0,51,0],[8,55,1],[-6,61,-4]],'#bb6a49',.45);wire([[2,51,0],[10,56,1],[-5,61,-4]],'#424f44',.45);
 wire([[-41,55,0],[-35,49,-6],[-19,68,-8],[-6,72,-3]],'#697567',.28);
 wire([[0,8,1],[0,18,-8],[0,59,-6]],'#c3a45c',.75);
 for(const [id,g]of partGroups){g.traverse(o=>{if(o.isMesh){o.userData.partId=id;pickables.push(o);}});if(keyParts.includes(id)){const p=parts.find(p=>p.id===id),b=document.createElement('button');b.className='hotspot';b.textContent=p.no;b.title=p.name;b.setAttribute('aria-label',`查看 ${p.name}`);b.addEventListener('click',()=>choosePart(id));$('#hotspots').append(b);hotspots.set(id,b);}}
}
function requestFrame(){if(!renderer||framePending)return;framePending=true;requestAnimationFrame(render);}
function render(){framePending=false;if(!renderer)return;controls.update();scene.updateMatrixWorld(true);renderer.render(scene,camera);const el=$('#stage'),r=el.getBoundingClientRect();for(const[id,b]of hotspots){const g=partGroups.get(id),v=g.getWorldPosition(new THREE.Vector3());if(id==='keys')v.set(0,108,12).add(g.position);v.project(camera);b.style.left=`${(v.x*.5+.5)*r.width}px`;b.style.top=`${(-v.y*.5+.5)*r.height}px`;b.hidden=state.view==='assembled'||!g.visible||v.z>1||v.z< -1||Math.abs(v.x)>.93||Math.abs(v.y)>.88;}}
function resize(){if(!renderer)return;const stage=$('#stage'),w=stage.clientWidth,h=stage.clientHeight;if(!w||!h)return;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();requestFrame();}
function setView(view){state.view=view;$$('[data-view]').forEach(b=>{b.classList.toggle('active',b.dataset.view===view);b.setAttribute('aria-pressed',String(b.dataset.view===view));});if(!product)return;const xray=view!=='assembled',explode=view==='exploded';product.setXray(xray);product.setExplode(explode?.8:0);
 product.group.traverse(o=>{if(o.isMesh){const materials=Array.isArray(o.material)?o.material:[o.material];for(const m of materials){const original=baseMaterials.get(m);if(!original)continue;if(xray){const key=o.userData.controlId;const shell=/shell|cap|inlay/.test(o.name);m.transparent=true;m.opacity=key?.36:shell?.11:.14;m.depthWrite=false;}else{m.transparent=original.transparent;m.opacity=original.opacity;m.depthWrite=original.depthWrite;}m.needsUpdate=true;}}});
 internals.visible=xray;for(const g of partGroups.values()){g.position.copy(g.userData.base).addScaledVector(g.userData.explode,explode?1:0);g.visible=true;}
 internals.children.filter(c=>c.userData.wire).forEach(w=>w.visible=!explode);
 if(explode){camera.position.set(156,133,234);controls.target.set(0,62,0);}else{camera.position.set(138,119,219);controls.target.set(-5,59,0);}
 controls.update();requestFrame();
}
$$('[data-view]').forEach(b=>b.addEventListener('click',()=>setView(b.dataset.view)));
$('#view-reset').addEventListener('click',()=>setView(state.view));
$('#view-bottom').addEventListener('click',()=>{if(!renderer)return;setView('assembled');choosePart('reset');camera.position.set(75,-140,145);controls.target.set(0,25,0);controls.update();requestFrame();});
function init3D(){try{
 const stage=$('#stage');scene=new THREE.Scene();camera=new THREE.PerspectiveCamera(32,1,.1,1500);
 renderer=new THREE.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true});renderer.setPixelRatio(Math.min(window.devicePixelRatio,2));renderer.setClearColor(0x000000,0);renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.1;renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;stage.prepend(renderer.domElement);
 renderer.domElement.setAttribute('aria-label','硬件三维概念模型：使用鼠标拖动旋转，器件也可通过右侧编号按钮选择');
 const pmrem=new THREE.PMREMGenerator(renderer),room=new RoomEnvironment(),target=pmrem.fromScene(room,.04);scene.environment=target.texture;room.dispose();pmrem.dispose();
 scene.add(new THREE.HemisphereLight(0xffffee,0x7a9580,2));const light=new THREE.DirectionalLight(0xfffae6,3);light.position.set(60,190,100);light.castShadow=true;light.shadow.mapSize.set(2048,2048);Object.assign(light.shadow.camera,{left:-120,right:120,top:180,bottom:-90,near:1,far:500});light.shadow.bias=-.0003;scene.add(light);
 const floor=new THREE.Mesh(new THREE.PlaneGeometry(600,600),new THREE.ShadowMaterial({opacity:.09}));floor.rotation.x=-Math.PI/2;floor.position.y=-21;floor.receiveShadow=true;scene.add(floor);
 product=createReferenceProduct('lower');scene.add(product.group);
 // This workbench owns its selection placeholders; avoid duplicating the prototype's internal stack.
 if(product.internals?.group)product.internals.group.visible=false;
 // Exterior location marker only; this does not cut a manufacturing bore in the shell.
 const pinhole=new THREE.Mesh(new THREE.CircleGeometry(.7,24),new THREE.MeshBasicMaterial({color:'#35473d',side:THREE.DoubleSide}));
 pinhole.name='reset-pinhole-location-concept';pinhole.position.set(-10,-.14,-9);pinhole.rotation.x=Math.PI/2;product.group.add(pinhole);
 product.group.traverse(o=>{if(o.isMesh){for(const m of(Array.isArray(o.material)?o.material:[o.material]))if(!baseMaterials.has(m))baseMaterials.set(m,{opacity:m.opacity,transparent:m.transparent,depthWrite:m.depthWrite});}});
 hardware();controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=false;controls.minDistance=160;controls.maxDistance=500;controls.maxPolarAngle=Math.PI*.9;controls.enablePan=false;controls.addEventListener('change',requestFrame);
 renderer.domElement.addEventListener('pointerdown',e=>{pointerDown={x:e.clientX,y:e.clientY};});
 renderer.domElement.addEventListener('pointerup',e=>{if(!pointerDown||Math.hypot(e.clientX-pointerDown.x,e.clientY-pointerDown.y)>5||state.view==='assembled')return;pointerDown=null;const r=renderer.domElement.getBoundingClientRect(),ray=new THREE.Raycaster();ray.setFromCamera(new THREE.Vector2((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1),camera);const hit=ray.intersectObjects(pickables,false).find(h=>{let o=h.object;while(o){if(!o.visible)return false;o=o.parent;}return true;});if(hit)choosePart(hit.object.userData.partId);});
 renderer.domElement.addEventListener('webglcontextlost',e=>{e.preventDefault();$('#stage-loading').hidden=false;$('#stage-loading').textContent='三维上下文已中断，请刷新恢复；选型清单仍可使用。';});
 resizeObserver=new ResizeObserver(resize);resizeObserver.observe(stage);setView('xray');choosePart('mcu');resize();$('#stage-loading').hidden=true;document.body.dataset.modelReady='true';
 }catch(error){console.error('Hardware view:',error);$('#stage-loading').textContent='当前浏览器无法显示 WebGL。器件说明、清单和续航计算仍可使用。';document.body.dataset.modelReady='false';}}

renderBOM();choosePart('mcu');setMode('hybrid');init3D();
document.body.dataset.ready='true';
