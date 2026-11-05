import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { createReferenceProduct } from './reference-product.js';
import { createHand } from './hand.js';
import { setupDemo } from './demo.js';
import { createSixViewBoard } from './six-view-board.js';

const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const stage = $('#stage');
const screen = $('#screen');
const drawCanvas = $('#draw-canvas');
const ctx = drawCanvas.getContext('2d');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
const state = {variant:'lower',mode:'product',review:false,structureView:'xray',stackExplode:0,mechanismPressed:false,grip:1,opacity:.4,voiceOffset:0,drawOffset:0,labels:true,autoRotate:false,view:'hero',xray:false,explode:false,theme:'light',voice:false,drawing:false,selected:false,cursor:{x:.5,y:.5},strokes:[],stroke:null};
let renderer, scene, camera, orbit, product, hand, demoController, groundShadow, floorRing, sixViewBoard;
let frameId=0, lastFrame=0, ready=false, lastShortVoice=0, voiceStarted=0;
const held = new Map();
const timers = new Map();
const keyboard = new Map();
const pointerActions = new Map();
const capturedPointers = new Map();
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
const actionIds=['left','right','voice','draw'];
const viewNames={hero:'自由视角',finger:'扳机侧 / 指腹操作面',palm:'掌心承托面',left:'左侧',right:'右侧',top:'俯视',bottom:'仰视'};

function status(text,kind='normal'){
  $('#event-text').textContent=text;
  $('#status-indicator').style.background=kind==='draw'?'#c5893a':kind==='voice'?'#3c947d':'#839277';
}
function actionLabel(id){return {left:'鼠标左键',right:'鼠标右键',voice:'语音扳机',draw:'绘图键'}[id];}
function contactFor(id){return id==='voice'?'index':id==='draw'?'ring':id;}
function pressVisual(id,on){
  product?.setPressed(id,on?1:0);
  if(product&&hand)fitReferenceHand();
  const contact=contactFor(id);
  hand?.setContact(contact,on||[...held.keys()].some(other=>other!==id&&contactFor(other)===contact)?1:0);
  $$(`[data-action="${id}"]`).forEach(el=>el.classList.toggle('active',on));
}
function setCursor(x,y){
  state.cursor={x:THREE.MathUtils.clamp(x,0,1),y:THREE.MathUtils.clamp(y,0,1)};
  $('#screen-cursor').style.left=`${state.cursor.x*100}%`;
  $('#screen-cursor').style.top=`${state.cursor.y*100}%`;
}
function recenter(){
  setCursor(.5,.5);
  $('#center-flash').classList.remove('flash');
  void $('#center-flash').offsetWidth;
  $('#center-flash').classList.add('flash');
  $('#context-menu').hidden=true;
  status('双击扳机：光标已回到屏幕中心。');
}
function simulateClick(id){
  if(id==='left'){
    state.selected=!state.selected;
    $('#target-card').classList.toggle('selected',state.selected);
    $('#context-menu').hidden=true;
    status(state.selected?'左击：已选择预览区域。':'左击：已取消选择。');
  }else{
    $('#context-menu').hidden=!$('#context-menu').hidden;
    status($('#context-menu').hidden?'右击：已收起上下文菜单。':'右击：已打开上下文菜单。');
  }
}
// Sources are stable tokens, e.g. pointer:4, key:Space, or demo.
// Adding another source extends the same physical hold without clicking again.
function startAction(id,source='demo'){
  if(!ready||!actionIds.includes(id))return false;
  source=String(source??'demo');
  const existing=held.get(id);
  if(existing){
    if(existing.sources.has(source))return false;
    existing.sources.add(source);return true;
  }
  const active={at:performance.now(),sources:new Set([source])};
  held.set(id,active);
  pressVisual(id,true);
  if(id==='left'||id==='right'){simulateClick(id);return true;}
  $$(`[data-action="${id}"]`).forEach(el=>el.classList.add('pressing'));
  const delay=id==='voice'?300:180;
  timers.set(id,setTimeout(()=>{
    if(held.get(id)!==active||!active.sources.size)return;
    timers.delete(id);
    if(id==='voice'){
      state.voice=true;lastShortVoice=0;voiceStarted=performance.now();
      $('#screen-state').hidden=false;
      status('语音输入中。松开扳机结束（状态模拟）。','voice');
    }else{
      state.drawing=true;state.stroke=null;
      $('#drawing-badge').hidden=false;
      screen.style.cursor='crosshair';
      status('绘图已开启：保持按住，在预览屏幕移动画圈。','draw');
    }
  },delay));
  return true;
}
function endAction(id,source='demo',cancelled=false){
  // Preserve endAction(id, true) as cancellation of the default demo source.
  if(typeof source==='boolean'){cancelled=source;source='demo';}
  source=String(source??'demo');
  const active=held.get(id);
  if(!active||!active.sources.delete(source))return false;
  if(active.sources.size)return true;
  held.delete(id);
  if(timers.has(id)){clearTimeout(timers.get(id));timers.delete(id);}
  pressVisual(id,false);
  $$(`[data-action="${id}"]`).forEach(el=>el.classList.remove('pressing'));
  if(id==='voice'){
    const elapsed=performance.now()-active.at;
    if(state.voice){
      state.voice=false;$('#screen-state').hidden=true;
      status(cancelled?'语音演示已停止。':'模拟转写：「请调整我圈出的这部分界面。」');
      lastShortVoice=0;
    }else if(cancelled){lastShortVoice=0;
    }else if(elapsed<300){
      const now=performance.now();
      if(lastShortVoice&&now-lastShortVoice<350){recenter();lastShortVoice=0;}
      else{lastShortVoice=now;status('短按一次。再次短按可居中；持续按住可输入语音。');}
    }
  }else if(id==='draw'){
    const wasDrawing=state.drawing;
    state.drawing=false;state.stroke=null;
    $('#drawing-badge').hidden=true;
    screen.style.cursor='';
    if(wasDrawing)status(cancelled?'已停止圈画。':`圈画结束，已保留 ${state.strokes.length} 段笔迹。`,'draw');
  }
  return true;
}
function stopAll(cancelled=true){
  const count=held.size, wasVoice=state.voice, wasDrawing=state.drawing;
  // Direct, bounded reset: no synthetic releases, clicks, or timer callbacks.
  for(const timer of timers.values())clearTimeout(timer);
  timers.clear();held.clear();keyboard.clear();pointerActions.clear();
  const captures=[...capturedPointers.entries()];capturedPointers.clear();
  for(const [id,el] of captures){
    try{if(el.hasPointerCapture(id))el.releasePointerCapture(id);}catch{}
  }
  for(const id of actionIds){
    pressVisual(id,false);
    $$(`[data-action="${id}"]`).forEach(el=>el.classList.remove('pressing'));
  }
  state.voice=false;state.drawing=false;state.stroke=null;
  lastShortVoice=0;voiceStarted=0;
  $('#screen-state').hidden=true;$('#drawing-badge').hidden=true;
  $('#voice-time').textContent='0.0s';screen.style.cursor='';
  if(orbit)orbit.enabled=true;
  if(renderer)renderer.domElement.style.cursor='grab';
  if(wasVoice)status(cancelled?'语音演示已停止。':'语音演示已结束。');
  else if(wasDrawing)status(cancelled?'已停止圈画。':'圈画已结束。','draw');
  return count;
}
function capturePointer(e,el){
  capturedPointers.set(e.pointerId,el);
  try{el.setPointerCapture(e.pointerId);}catch{if(capturedPointers.get(e.pointerId)===el)capturedPointers.delete(e.pointerId);}
}
function releaseCapture(id){
  const el=capturedPointers.get(id);capturedPointers.delete(id);
  try{if(el?.hasPointerCapture(id))el.releasePointerCapture(id);}catch{}
}
function updateOrbitInput(){
  if(orbit)orbit.enabled=![...pointerActions.values()].some(entry=>entry.model);
}
function beginPointerAction(e,id,el,model=false){
  if(!ready)return false;
  if(pointerActions.has(e.pointerId))releasePointerAction(e.pointerId,true);
  const source=`pointer:${e.pointerId}`;
  if(!startAction(id,source))return false;
  pointerActions.set(e.pointerId,{id,source,model});
  capturePointer(e,el);updateOrbitInput();return true;
}
function releasePointerAction(pointerId,cancelled=false){
  const entry=pointerActions.get(pointerId);
  // Delete first: releasing capture may synchronously emit lostpointercapture.
  pointerActions.delete(pointerId);
  if(entry)endAction(entry.id,entry.source,cancelled);
  releaseCapture(pointerId);updateOrbitInput();return !!entry;
}
function lostPointerCapture(e){
  // A late loss from an old element must not cancel a newer capture of this ID.
  if(capturedPointers.get(e.pointerId)===e.currentTarget)releasePointerAction(e.pointerId,true);
}
function beginKeyboardAction(code,id){
  if(keyboard.has(code))return;
  const source=`key:${code}`;
  if(startAction(id,source))keyboard.set(code,{id,source});
}
function pointInScreen(e){
  const r=screen.getBoundingClientRect();
  const x=(e.clientX-r.left)/r.width,y=(e.clientY-r.top)/r.height;
  return {x,y,inside:x>=0&&x<=1&&y>=0&&y<=1};
}
function addPoint(x,y){
  if(!state.stroke){state.stroke=[];state.strokes.push(state.stroke);}
  const last=state.stroke[state.stroke.length-1];
  if(!last||Math.hypot(x-last.x,y-last.y)>.001){state.stroke.push({x,y});redraw();}
}
function redraw(){
  const dpr=window.devicePixelRatio||1;
  const w=drawCanvas.width/dpr,h=drawCanvas.height/dpr;
  ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);
  ctx.strokeStyle='#edb660';ctx.lineWidth=2.4;ctx.lineCap='round';ctx.lineJoin='round';
  for(const points of state.strokes){
    if(!points.length)continue;
    ctx.beginPath();ctx.moveTo(points[0].x*w,points[0].y*h);
    for(let i=1;i<points.length;i++)ctx.lineTo(points[i].x*w,points[i].y*h);
    if(points.length===1)ctx.lineTo(points[0].x*w+.1,points[0].y*h+.1);
    ctx.stroke();
  }
}
function resizeScreen(){
  const r=screen.getBoundingClientRect(),dpr=window.devicePixelRatio||1;
  drawCanvas.width=Math.round(r.width*dpr);drawCanvas.height=Math.round(r.height*dpr);redraw();
}

function updateMode(mode){
  state.mode=mode;
  $$('[data-mode]').forEach(el=>el.classList.toggle('active',el.dataset.mode===mode));
  hand.group.visible=mode!=='product';
  hand.setOpacity(mode==='grip'?1:state.opacity);
  $('#opacity-range').disabled=mode!=='ghost';
  $('#grip-range').disabled=mode==='product';
  $('#view-caption').textContent=`C · 背键对比 / ${mode==='grip'?'实体握持':mode==='ghost'?'透明手掌':'单独产品'}`;
  if(groundShadow)groundShadow.position.y=mode==='product'?-.6:-62;
  if(floorRing)floorRing.visible=mode!=='product';
  updateLabels();
}
function makeProduct(id){
  const result=createReferenceProduct(id);
  for(const [key,obj] of Object.entries(result.controls))obj.userData.controlId=key;
  return result;
}
function fitReferenceHand(){
  // One fixed hand/palm reference. Only distal contact poses follow button placement.
  hand.setPalmOffset(0);
  product.setExplode(0);
  hand.setControlTargets(product.anchors, product.normals);
  product.setExplode(state.review?state.stackExplode:state.explode?1:0);
}
function updateVariantText(){
  const dims=product.metadata?.dimensions;
  $('#variant-dimensions').textContent=Array.isArray(dims)?`${dims.join(' × ')} mm`:dims||'116 × 52 × 46 mm';
}
const viewPositions={hero:[-200,165,290],finger:[0,46,400],palm:[0,46,-400],left:[-400,46,0],right:[400,46,0],top:[0,450,0],bottom:[0,-400,0]};
function setView(name){
  state.view=name;
  const p=viewPositions[name]||viewPositions.hero;
  const targetY=state.mode==='product'?59:38;
  orbit.target.set(0,targetY,0);
  camera.position.set(...p);
  if(['finger','palm','left','right'].includes(name))camera.position.y=targetY;
  camera.up.set(0,1,0);
  // Orient the plan view like the selected reference: far R upper-left,
  // near L lower-right, while retaining the same product coordinate system.
  if(name==='top')camera.up.set(1,0,0);
  if(name==='bottom')camera.up.set(-1,0,0);
  if(name==='top'||name==='bottom')camera.position.z=.001;
  camera.lookAt(orbit.target);camera.zoom=name==='top'||name==='bottom'?1.65:state.mode==='product'?1.45:1;
  camera.updateProjectionMatrix();orbit.update();
  $$('[data-view]').forEach(el=>el.classList.toggle('active',el.dataset.view===name));
  if(name!=='hero'){state.autoRotate=false;orbit.autoRotate=false;$('#auto-rotate').classList.remove('active');$('#auto-rotate').setAttribute('aria-pressed','false');}
  updateLabels();
}
function updateLabels(){
  if(!ready||!state.labels)return;
  const w=stage.clientWidth,h=stage.clientHeight,narrow=w<480;
  scene.updateMatrixWorld(true);
  const top=product.anchors.left.clone().add(product.anchors.right).multiplyScalar(.5);
  let entries=[{id:'thumb',p:top,side:-1,dy:-75},{id:'voice',p:product.anchors.voice,side:1,dy:-20},{id:'draw',p:product.anchors.draw,side:1,dy:50},{id:'palm',p:product.anchors.palm,side:-1,dy:65}];
  const ordinary={thumb:['拇指双键','近 L 左击 / 远 R 右击'],voice:['食指 · 语音扳机','长按语音 / 双击居中'],draw:['无名指 · 背侧绘图键','按住圈画 / 松开停止'],palm:['掌心承托面','固定曲面，承担握持']};
  const structural={thumb:['主板 + ESP32-S3','24 × 42 × 1 mm 板体'],voice:['贴壳语音键 · 直压导向','SKQGAFE010 · 0.98 N'],draw:['低位电池占位','20 × 40 × 6 mm · 待选型'],palm:['底部 USB-C 小板','插拔力传到固定支架']};
  for(const [id,words] of Object.entries(state.review?structural:ordinary)){const el=$(`[data-label="${id}"]`);el.querySelector('b').textContent=words[0];el.querySelector('small').textContent=words[1];}
  if(state.review){entries=[{id:'thumb',p:new THREE.Vector3(0,77,-7-state.stackExplode*22),side:-1,dy:-80},{id:'voice',p:product.anchors.voice.clone(),side:1,dy:-40},{id:'draw',p:new THREE.Vector3(0,31,-2+state.stackExplode*24),side:1,dy:35},{id:'palm',p:new THREE.Vector3(0,4-state.stackExplode*18,1),side:-1,dy:30}];}
  let paths='';
  for(const entry of entries){
    const el=$(`[data-label="${entry.id}"]`);
    if(state.review&&(state.structureView==='assembled'||(state.structureView==='trigger'&&entry.id!=='voice'))){el.style.opacity=0;continue;}
    if(entry.id==='palm'&&state.mode==='product'&&state.view==='finger'){el.style.opacity=0;continue;}
    const p=entry.p.clone().applyMatrix4(product.group.matrixWorld).project(camera);
    const px=(p.x+1)*w/2,py=(-p.y+1)*h/2;
    const lw=narrow?114:180;
    let lx=entry.side<0?Math.min(px-lw-(narrow?25:90),w*.09):Math.max(px+(narrow?28:90),w*.70);
    lx=THREE.MathUtils.clamp(lx,14,w-lw-9);
    const ly=THREE.MathUtils.clamp(py+entry.dy,94,h-140);
    el.style.left=`${lx}px`;el.style.top=`${ly}px`;
    const visible=p.z>-1&&p.z<1&&px>-10&&px<w+10&&py>65&&py<h-85;
    el.style.opacity=visible?(state.mode==='grip'?.85:1):0;
    if(visible){
      const endX=entry.side<0?lx+Math.min(lw-12,narrow?105:147):lx-5;
      const endY=ly+10;
      paths+=`<path d="M ${px.toFixed(1)} ${py.toFixed(1)} L ${(endX+px)/2} ${endY} L ${endX} ${endY}"/><circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="2.7"/>`;
    }
  }
  $('#label-lines').innerHTML=paths;
}
function pickControl(e){
  const r=renderer.domElement.getBoundingClientRect();
  pointer.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);
  scene.updateMatrixWorld(true);camera.updateMatrixWorld(true);
  raycaster.setFromCamera(pointer,camera);
  const surfaces=[product.group];
  // Ghost mode exposes the product; a solid hand is a real occluding surface.
  if(state.mode==='grip'&&hand.group.visible)surfaces.push(hand.group);
  const hits=raycaster.intersectObjects(surfaces,true);
  for(const hit of hits){
    let visible=true,obj=hit.object;
    while(obj){if(!obj.visible){visible=false;break;}obj=obj.parent;}
    const materials=Array.isArray(hit.object.material)?hit.object.material:[hit.object.material];
    const material=materials[hit.face?.materialIndex??0];
    if(!visible||!material||material.visible===false||(material.transparent&&material.opacity<=0))continue;
    obj=hit.object;
    while(obj){
      if(actionIds.includes(obj.userData.controlId))return obj.userData.controlId;
      obj=obj.parent;
    }
    // The first visible shell/pad/hand hit blocks controls farther along the ray.
    // Even the translucent x-ray shell must not make a back-side key clickable.
    return null;
  }
  return null;
}
const moduleNames={frame:'承力内架',trigger:'食指机构',drawing:'绘图开关',mainboard:'主板 / S3',battery:'电池 / 托架',usb:'USB-C',topControls:'顶部双键',audioRf:'声学 / 天线',harness:'线束 / 排线'};
function inspectPart(data={}){
  const d=data.metadata||data;
  $('#stack-part-status').textContent=d.status||'CONCEPT ONLY';
  $('#stack-part-title').textContent=d.title||d.name||'内部结构占位';
  const dim=Array.isArray(d.dimension)?d.dimension.join(' × ')+' mm':d.dimension||d.dimensions||'';
  $('#stack-part-material').textContent=[d.material,dim].filter(Boolean).join(' · ');
  $('#stack-part-note').textContent=d.note||d.description||'估算位置与形状，装配配合待结构 CAD 校核。';
}
function pickInternalPart(e){
  if(state.structureView==='assembled')return;
  const r=renderer.domElement.getBoundingClientRect();
  pointer.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);
  scene.updateMatrixWorld(true);camera.updateMatrixWorld(true);raycaster.setFromCamera(pointer,camera);
  for(const hit of raycaster.intersectObject(product.internals.group,true)){
    if(hit.object.isLine||['envelope','keepout'].includes(hit.object.userData.category))continue;
    let object=hit.object,visible=true;while(object){if(!object.visible)visible=false;object=object.parent;}
    if(!visible)continue;
    object=hit.object;
    while(object&&object!==product.internals.group){if(object.userData.title||object.userData.metadata){inspectPart(object.userData);return;}object=object.parent;}
  }
}
function countModules(){
  const inputs=$$('#stack-modules input');$('#stack-module-count').textContent=`${inputs.filter(el=>el.checked).length} / ${inputs.length}`;
}
function setupModules(){
  $('#stack-modules').innerHTML=Object.entries(moduleNames).map(([id,name])=>`<label><input type="checkbox" data-module="${id}" checked><span>${name}</span></label>`).join('');
  $$('#stack-modules input').forEach(el=>el.addEventListener('change',()=>{product.internals.setModuleVisible(el.dataset.module,el.checked);countModules();}));countModules();
}
function releaseMechanism(){state.mechanismPressed=false;product?.setPressed('voice',0);$('#structure-press').setAttribute('aria-pressed','false');$('#structure-press').textContent='按下语音键 · 看直压行程';}
function applyStructureView(name='xray'){
  stopAll();releaseMechanism();state.structureView=name;
  state.stackExplode=name==='exploded'?.7:0;state.explode=state.stackExplode>0;state.xray=name!=='assembled';
  product.setVoiceOffset(0);product.setDrawOffset(0);state.voiceOffset=state.drawOffset=0;
  $('#voice-offset').value=$('#draw-offset').value=0;$('#voice-offset-value').textContent=$('#offset-value').textContent='C 方案基准';
  product.setXray(state.xray);product.setExplode(state.stackExplode);
  $('#shell-xray').checked=state.xray;$('#explode').checked=state.explode;
  $('#stack-explode').value=state.stackExplode*100;$('#stack-explode-value').textContent=`${Math.round(state.stackExplode*100)}%`;
  $$('[data-structure-view]').forEach(el=>el.classList.toggle('active',el.dataset.structureView===name));
  const harness=$('#stack-modules input[data-module="harness"]');if(harness){harness.checked=!state.explode;product.internals.setModuleVisible('harness',!state.explode);countModules();}
  setView(name==='trigger'?'right':'hero');
  if(name==='trigger'){orbit.target.set(0,93,9);camera.position.set(210,126,172);camera.zoom=3;camera.lookAt(orbit.target);camera.updateProjectionMatrix();orbit.update();}
  else if(name==='exploded'){camera.zoom=1.23;camera.updateProjectionMatrix();}
  $('#view-caption').textContent=`C 基准 / ${{assembled:'完整外观',xray:'内部占位透视',exploded:'分层检视',trigger:'食指机构特写'}[name]} · 结构草案`;
  $('#structure-caption').textContent=name==='trigger'?'键帽沿导向直压标准轻触开关，开关自身复位。点击按钮查看 0.25 mm 标称行程。':name==='exploded'?'分离仅用于检查：主板向后、电池和按键向前、顶板向上、USB 向下。不是实际抽出方向的验证。':name==='assembled'?'回到完整外观，内部占位由外壳遮挡。请选择透视或分层查看固定与走线。':'青绿为板卡，银灰为电池，浅金线框为预留空间。点击内部零件可查看说明。';
}
function selectInspector(name){
  stopAll();releaseMechanism();state.review=name==='structure';
  for(const id of ['structure','grip','interaction'])$(`#${id}-panel`).hidden=id!==name;
  $('.screen-panel').hidden=state.review;
  $$('[data-inspector]').forEach(el=>{const selected=el.dataset.inspector===name;el.classList.toggle('active',selected);el.setAttribute('aria-selected',String(selected));});
  if(state.review){updateMode('product');applyStructureView('xray');}
  else{state.stackExplode=0;state.explode=false;state.xray=false;product.setXray(false);product.setExplode(0);$('#shell-xray').checked=$('#explode').checked=false;updateMode(state.mode);setView('hero');}
}
function initialize3D(){
  renderer=new THREE.WebGLRenderer({antialias:true,alpha:true,powerPreference:'high-performance',preserveDrawingBuffer:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio,2));
  renderer.setClearColor(0x000000,0);
  renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.0;
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;
  stage.insertBefore(renderer.domElement,stage.firstChild);
  scene=new THREE.Scene();
  camera=new THREE.OrthographicCamera(-140,140,120,-120,.1,1600);
  camera.position.set(230,180,270);
  orbit=new OrbitControls(camera,renderer.domElement);
  orbit.target.set(0,38,0);orbit.enableDamping=true;orbit.dampingFactor=.09;orbit.minZoom=.55;orbit.maxZoom=3;orbit.enablePan=true;orbit.autoRotateSpeed=.65;
  orbit.addEventListener('start',()=>{$$('[data-view]').forEach(el=>el.classList.toggle('active',el.dataset.view==='hero'));state.view='hero';});
  scene.add(new THREE.HemisphereLight(0xffffff,0x73747a,1.25));
  const key=new THREE.DirectionalLight(0xfffaf4,3.2);key.position.set(-150,250,180);key.castShadow=true;key.shadow.mapSize.set(2048,2048);Object.assign(key.shadow.camera,{left:-180,right:180,top:240,bottom:-180,near:1,far:700});key.shadow.bias=-.0005;key.shadow.normalBias=.3;scene.add(key);
  const rim=new THREE.DirectionalLight(0xf0f4ff,1.7);rim.position.set(180,90,-170);scene.add(rim);
  const pmrem=new THREE.PMREMGenerator(renderer);const room=new RoomEnvironment();const env=pmrem.fromScene(room,.04);scene.environment=env.texture;scene.environmentIntensity=.7;room.dispose();pmrem.dispose();
  product=makeProduct(state.variant);hand=createHand();fitReferenceHand();scene.add(product.group,hand.group);
  hand.group.traverse(o=>{if(o.isMesh){o.castShadow=false;o.receiveShadow=true;}});
  groundShadow=new THREE.Mesh(new THREE.PlaneGeometry(450,450),new THREE.ShadowMaterial({opacity:.10}));groundShadow.rotation.x=-Math.PI/2;groundShadow.position.y=-.6;groundShadow.receiveShadow=true;scene.add(groundShadow);
  floorRing=new THREE.Mesh(new THREE.RingGeometry(67,67.3,100),new THREE.MeshBasicMaterial({color:0xaab59f,transparent:true,opacity:.19,side:THREE.DoubleSide}));floorRing.rotation.x=-Math.PI/2;floorRing.position.y=-61.9;scene.add(floorRing);
  function resize(){
    const w=stage.clientWidth,h=stage.clientHeight,ratio=w/h;
    const hh=w<480?131:120;
    camera.left=-hh*ratio;camera.right=hh*ratio;camera.top=hh;camera.bottom=-hh;
    camera.updateProjectionMatrix();renderer.setSize(w,h);updateLabels();
  }
  new ResizeObserver(resize).observe(stage);
  renderer.domElement.addEventListener('webglcontextlost',e=>{e.preventDefault();$('#stage-error').hidden=false;stopAll();});
  renderer.domElement.addEventListener('pointerdown',e=>{
    if(e.button!==0)return;
    if(state.review){pickInternalPart(e);return;}
    const id=pickControl(e);
    if(!id)return;
    e.preventDefault();e.stopImmediatePropagation();
    beginPointerAction(e,id,renderer.domElement,true);
  },true);
  renderer.domElement.addEventListener('pointermove',e=>{if(!pointerActions.has(e.pointerId))renderer.domElement.style.cursor=state.review?'grab':pickControl(e)?'pointer':'grab';});
  renderer.domElement.addEventListener('lostpointercapture',lostPointerCapture);
  renderer.domElement.addEventListener('contextmenu',e=>e.preventDefault());
  ready=true;resize();updateMode('product');setView('hero');updateVariantText();
  $('#loading').hidden=true;
  function animate(t){
    frameId=requestAnimationFrame(animate);
    orbit.update();renderer.render(scene,camera);
    if(t-lastFrame>70){updateLabels();lastFrame=t;}
    if(state.voice)$('#voice-time').textContent=`${((performance.now()-voiceStarted)/1000).toFixed(1)}s`;
  }
  frameId=requestAnimationFrame(animate);
  document.documentElement.dataset.ready='true';
}

$$('[data-action]').forEach(el=>{
  el.addEventListener('pointerdown',e=>{
    if(e.button!==0||!ready)return;
    e.preventDefault();
    beginPointerAction(e,el.dataset.action,el);
  });
  el.addEventListener('lostpointercapture',lostPointerCapture);
  el.addEventListener('contextmenu',e=>e.preventDefault());
  el.addEventListener('keydown',e=>{if(e.code==='Enter'||e.code==='NumpadEnter'){e.preventDefault();if(!e.repeat)beginKeyboardAction(e.code,el.dataset.action);}});
});
window.addEventListener('pointerup',e=>{releasePointerAction(e.pointerId);if(state.drawing)state.stroke=null;});
window.addEventListener('pointercancel',e=>{releasePointerAction(e.pointerId,true);if(state.drawing)state.stroke=null;});
window.addEventListener('blur',()=>stopAll());
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopAll();});
window.addEventListener('pointermove',e=>{
  const p=pointInScreen(e);
  if(p.inside){setCursor(p.x,p.y);if(state.drawing)addPoint(p.x,p.y);}
  else if(state.drawing)state.stroke=null;
});
screen.addEventListener('pointerdown',e=>{
  const p=pointInScreen(e);setCursor(p.x,p.y);
  if(state.drawing){e.preventDefault();capturePointer(e,screen);addPoint(p.x,p.y);}
  else if(!e.target.closest('#context-menu'))$('#context-menu').hidden=true;
});
screen.addEventListener('lostpointercapture',lostPointerCapture);
screen.addEventListener('contextmenu',e=>{e.preventDefault();simulateClick('right');});
const keyMap={Digit1:'left',Numpad1:'left',Digit2:'right',Numpad2:'right',Space:'voice',KeyD:'draw'};
window.addEventListener('keydown',e=>{
  if(e.code==='Escape'){stopAll();$('#context-menu').hidden=true;return;}
  if(e.ctrlKey||e.metaKey||e.altKey||e.target.matches('input,textarea,[contenteditable="true"]'))return;
  const id=keyMap[e.code];if(!id||e.repeat)return;
  e.preventDefault();beginKeyboardAction(e.code,id);
});
window.addEventListener('keyup',e=>{const entry=keyboard.get(e.code);if(entry){e.preventDefault();keyboard.delete(e.code);endAction(entry.id,entry.source);}});
$('#clear-drawing').addEventListener('click',()=>{state.strokes=[];state.stroke=null;redraw();status('已清除全部圈画。');});
$$('[data-context]').forEach(el=>el.addEventListener('click',()=>{$('#context-menu').hidden=true;status(`模拟指令：「${el.dataset.context}」。`);}));
$$('[data-mode]').forEach(el=>el.addEventListener('click',()=>{if(ready){if(state.review)selectInspector('grip');updateMode(el.dataset.mode);setView(state.view);}}));
$$('[data-view]').forEach(el=>el.addEventListener('click',()=>{if(ready)setView(el.dataset.view);}));
$('#grip-range').addEventListener('input',e=>{if(!ready)return;state.grip=+e.target.value/100;hand.setPose(state.grip);$('#grip-value').textContent=state.grip===1?'自然握持':state.grip===0?'张开手掌':`${Math.round(state.grip*100)}% 握合`;});
$('#opacity-range').addEventListener('input',e=>{if(!ready)return;state.opacity=1-(+e.target.value/100);hand.setOpacity(state.opacity);$('#opacity-value').textContent=`${e.target.value}%`;});
$('#draw-offset').addEventListener('input',e=>{if(!ready)return;demoController?.cancel();stopAll();state.drawOffset=+e.target.value;product.setDrawOffset(state.drawOffset);fitReferenceHand();$('#offset-value').textContent=state.drawOffset===0?'C 方案基准':`${state.drawOffset>0?'+':''}${state.drawOffset} mm`;status(`绘图键相对 C 方案${state.drawOffset===0?'复位':`${state.drawOffset>0?'上移':'下移'} ${Math.abs(state.drawOffset)} mm`}。`);});
$('#voice-offset').addEventListener('input',e=>{if(!ready)return;demoController?.cancel();stopAll();state.voiceOffset=+e.target.value;product.setVoiceOffset(state.voiceOffset);fitReferenceHand();$('#voice-offset-value').textContent=state.voiceOffset===0?'C 方案基准':`${state.voiceOffset>0?'+':''}${state.voiceOffset} mm`;status(`食指扳机相对 C 方案${state.voiceOffset===0?'复位':`${state.voiceOffset>0?'上移':'下移'} ${Math.abs(state.voiceOffset)} mm`}。`);});
$('#labels-toggle').addEventListener('click',()=>{state.labels=!state.labels;$('.viewer').classList.toggle('labels-off',!state.labels);$('#labels-toggle').classList.toggle('active',state.labels);$('#labels-toggle').setAttribute('aria-pressed',String(state.labels));});
$('#shell-xray').addEventListener('change',e=>{if(ready){state.xray=e.target.checked;product.setXray(state.xray);}});
$('#explode').addEventListener('change',e=>{if(ready){state.explode=e.target.checked;product.setExplode(state.explode?1:0);product.setXray(state.explode||state.xray);status(state.explode?'已分离内部模块；分离位置仅供检视。':'结构已回到装配位置。');}});
$('#auto-rotate').addEventListener('click',()=>{if(!ready)return;state.autoRotate=!state.autoRotate;orbit.autoRotate=state.autoRotate;$('#auto-rotate').classList.toggle('active',state.autoRotate);$('#auto-rotate').setAttribute('aria-pressed',String(state.autoRotate));});
$$('[data-theme]').forEach(el=>el.addEventListener('click',()=>{if(!ready)return;state.theme=el.dataset.theme;product.setTheme(state.theme);$$('[data-theme]').forEach(b=>b.classList.toggle('active',b===el));}));
$('#reset-all').addEventListener('click',()=>{
  if(!ready)return;stopAll();releaseMechanism();state.review=false;state.stackExplode=0;
  state.grip=1;state.opacity=.4;state.voiceOffset=0;state.drawOffset=0;state.strokes=[];state.stroke=null;state.selected=false;state.xray=false;state.explode=false;state.theme='light';state.labels=true;state.autoRotate=false;lastShortVoice=0;
  hand.setPose(1);product.setVoiceOffset(0);product.setDrawOffset(0);product.setXray(false);product.setExplode(0);product.setTheme('light');fitReferenceHand();
  $('#grip-range').value=100;$('#grip-value').textContent='自然握持';$('#opacity-range').value=60;$('#opacity-value').textContent='60%';$('#draw-offset').value=0;$('#offset-value').textContent='C 方案基准';$('#voice-offset').value=0;$('#voice-offset-value').textContent='C 方案基准';
  $('#shell-xray').checked=false;$('#explode').checked=false;$('#context-menu').hidden=true;$('#target-card').classList.remove('selected');
  $('.viewer').classList.remove('labels-off');$('#labels-toggle').classList.add('active');$('#labels-toggle').setAttribute('aria-pressed','true');
  orbit.autoRotate=false;$('#auto-rotate').classList.remove('active');$('#auto-rotate').setAttribute('aria-pressed','false');
  $$('[data-theme]').forEach(el=>el.classList.toggle('active',el.dataset.theme==='light'));
  updateMode('product');setView('hero');setCursor(.5,.5);redraw();$('#stack-show-all').click();selectInspector('structure');status('已恢复 C 基准的结构草案。');
});
$('#reload').addEventListener('click',()=>location.reload());
$('#open-reference').addEventListener('click',()=>{demoController?.cancel();stopAll();$('#reference-dialog').showModal();});
$('#close-reference').addEventListener('click',()=>$('#reference-dialog').close());
$$('[data-inspector]').forEach(el=>el.addEventListener('click',()=>{
  if(ready)selectInspector(el.dataset.inspector);
}));
$$('[data-structure-view]').forEach(el=>el.addEventListener('click',()=>{if(ready)applyStructureView(el.dataset.structureView);}));
$('#stack-explode').addEventListener('input',e=>{
  if(!ready)return;releaseMechanism();state.stackExplode=+e.target.value/100;state.explode=state.stackExplode>0;state.xray=true;state.structureView=state.explode?'exploded':'xray';
  product.setXray(true);product.setExplode(state.stackExplode);$('#stack-explode-value').textContent=`${e.target.value}%`;$('#shell-xray').checked=true;$('#explode').checked=state.explode;
  $$('[data-structure-view]').forEach(el=>el.classList.toggle('active',el.dataset.structureView===state.structureView));
  product.internals.setModuleVisible('harness',!state.explode);$('#stack-modules input[data-module="harness"]').checked=!state.explode;countModules();
  if(state.explode){setView('hero');camera.zoom=1.23;camera.updateProjectionMatrix();}
  $('#view-caption').textContent=`C 基准 / 分层检视 ${e.target.value}% · 结构草案`;
});
$('#structure-press').addEventListener('click',()=>{if(!ready)return;state.mechanismPressed=!state.mechanismPressed;product.setPressed('voice',state.mechanismPressed?1:0);$('#structure-press').setAttribute('aria-pressed',String(state.mechanismPressed));$('#structure-press').textContent=state.mechanismPressed?'松开语音键 · 看复位位置':'按下语音键 · 看直压行程';});
$('#stack-show-all').addEventListener('click',()=>{if(!ready)return;$$('#stack-modules input').forEach(el=>{el.checked=true;product.internals.setModuleVisible(el.dataset.module,true);});countModules();});
$('#stack-export').addEventListener('click',async()=>{
  if(!ready)return;
  const button=$('#stack-export');button.disabled=true;
  try{
    renderer.render(scene,camera);
    const sheet=document.createElement('canvas');sheet.width=1600;sheet.height=1100;const c=sheet.getContext('2d');
    c.fillStyle='#f6f7f2';c.fillRect(0,0,1600,1100);c.fillStyle='#2e443a';c.font='500 32px sans-serif';c.fillText('AI KEY / C 背键 · 结构草案 02',52,66);
    c.font='17px sans-serif';c.fillStyle='#788478';c.fillText($('#view-caption').textContent,54,104);
    const source=renderer.domElement,k=Math.min(1030/source.width,880/source.height),w=source.width*k,h=source.height*k;
    c.drawImage(source,30+(1030-w)/2,145+(880-h)/2,w,h);
    const lines=[['贴壳背键','SKQGAFE010 × 2 / 直压导向','5.2 × 5.2 × 1.5 mm / 0.98 N'],['主板占位','24 × 42 × 1 mm','ESP32-S3 模组 18 × 19.2 × 3.2'],['低位电池','20 × 40 × 6 mm 未选型电芯','含余量 22 × 44 × 8；不推算容量'],['底部接口','USB-C 独立子板 + 内架支承','USB 组件预算 16 × 8 × 10'],['当前检视','分离 '+Math.round(state.stackExplode*100)+'% / '+(state.mechanismPressed?'扳机按下':'扳机复位'),'显隐模块 '+$('#stack-module-count').textContent]];
    lines.forEach(([title,a,b],i)=>{const y=205+i*151;c.fillStyle='#335f4f';c.font='500 23px sans-serif';c.fillText(title,1110,y);c.fillStyle='#6b7d70';c.font='16px sans-serif';c.fillText(a,1110,y+35);c.font='15px sans-serif';c.fillText(b,1110,y+63);});
    c.strokeStyle='#d5ddce';c.beginPath();c.moveTo(52,1025);c.lineTo(1548,1025);c.stroke();c.fillStyle='#8c9486';c.font='16px sans-serif';c.fillText('CONCEPT ONLY · 同一模型导出 · 壁厚、开孔、公差、声学、天线及电芯选型仍待工程验证',52,1060);
    const blob=await new Promise(resolve=>sheet.toBlob(resolve,'image/png'));if(!blob)throw new Error('Canvas export failed');
    const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=`AI键盘-C结构草案02-${state.structureView}.png`;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
    $('#stack-export-status').textContent='PNG 已生成，下载已发起。';
  }catch(error){console.error('Stack export failed',error);$('#stack-export-status').textContent='未能生成，请重试。';}finally{button.disabled=false;}
});
new ResizeObserver(resizeScreen).observe(screen);
window.addEventListener('pagehide',()=>{stopAll();cancelAnimationFrame(frameId);sixViewBoard?.dispose();});
try{initialize3D();resizeScreen();setupModules();selectInspector('structure');}catch(error){console.error('3D initialization failed',error);$('#loading').hidden=true;$('#stage-error').hidden=false;}
demoController=setupDemo({
  start:startAction,end:endAction,stop:stopAll,cursor:setCursor,point:addPoint,status,
  clear(){state.strokes=[];state.stroke=null;state.selected=false;$('#target-card').classList.remove('selected');$('#context-menu').hidden=true;redraw();}
});
$('#play-demo').disabled=!ready;
$('#reference-sheet').src=$('#reference-dialog img').src;
$('#open-reference-sheet').addEventListener('click',()=>$('#open-reference').click());
$('#show-six-views').addEventListener('click',()=>$('#six-view-section').scrollIntoView({behavior:reducedMotion?'instant':'smooth',block:'start'}));
$('#download-six-views').addEventListener('click',async()=>{
  try{const blob=await sixViewBoard?.download();if(!blob)throw new Error('No six-view image generated');$('#six-view-status').textContent='已生成 PNG，下载已发起。';}
  catch(error){console.error(error);$('#six-view-status').textContent='导出未完成，请重试。';}
});
if(ready)requestAnimationFrame(async()=>{
  try{
    sixViewBoard=await createSixViewBoard({createProduct:()=>createReferenceProduct('lower'),environment:scene.environment});
    if($('#six-view-canvas').dataset.renderState!=='ready')throw new Error($('#six-view-canvas').dataset.renderError||'Six-view canvas not ready');
    $('#download-six-views').disabled=false;
    $('#six-view-status').textContent='同一模型 · C 背键基准 · 暖灰配色。上方临时微调不改变本图。';
  }catch(error){console.error('Six-view rendering failed',error);$('#six-view-status').textContent='六视图未能生成；仍可使用上方的六个标准方向。';}
});

// Read-only diagnostic snapshot makes manual verification reproducible.
Object.defineProperty(window,'prototypeState',{get(){return {ready,variant:state.variant,mode:state.mode,review:state.review,structureView:state.structureView,stackExplode:state.stackExplode,mechanismPressed:state.mechanismPressed,grip:state.grip,opacity:state.opacity,voiceOffset:state.voiceOffset,drawOffset:state.drawOffset,voice:state.voice,drawing:state.drawing,strokes:state.strokes.map(s=>s.length),cursor:{...state.cursor},held:[...held.keys()],view:state.view,renderedMeshes:renderer?.info.render.calls??0};}});
