import * as THREE from 'three';
import {OrbitControls} from '../../../../prototype/node_modules/three/examples/jsm/controls/OrbitControls.js';
const {meshes,handMeshes,fitData,parameters}=window.__REVIEW_DATA;

const $=id=>document.getElementById(id);
const scene=new THREE.Scene();scene.background=new THREE.Color('#eef2ef');
const camera=new THREE.PerspectiveCamera(33,1,.1,2000);camera.up.set(0,1,0);
const renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.outputColorSpace=THREE.SRGBColorSpace;
renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=.95;
$('stage').appendChild(renderer.domElement);
const controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.target.set(25,66,-5);
scene.add(new THREE.HemisphereLight(0xffffff,0x899a95,1.4));
for(const [position,intensity] of [[[100,240,200],2],[[-160,60,0],.8],[[0,50,-200],.9]]){
 const l=new THREE.DirectionalLight(0xffffff,intensity);l.position.set(...position);scene.add(l);
}
const device=new THREE.Group(),hand=new THREE.Group(),bones=new THREE.Group(),markers=new THREE.Group();
scene.add(device,hand,bones,markers);
const pickable=[];const skinMats=[];let state={scale:1,pose:'L',showHand:true,showBones:false,xray:false,explode:0,pcb:true};
function make(m,parent,skin=false){
 const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(m.vertices.flat(),3));g.setIndex(m.triangles.flat());g.computeVertexNormals();
 const rgb=skin?[.39,.60,.69]:m.color;
 const mat=new THREE.MeshStandardMaterial({color:new THREE.Color().setRGB(...rgb,THREE.SRGBColorSpace),roughness:skin?.75:.7,metalness:m.name.includes('TRIM')?.45:0,side:THREE.DoubleSide});
 const obj=new THREE.Mesh(g,mat);obj.name=m.name;obj.userData=m;parent.add(obj);pickable.push(obj);if(skin)skinMats.push(mat);return obj;
}
for(const m of meshes)make(m,device);
for(const m of handMeshes)make(m,hand,true);
function boneLine(points,color){
 const g=new THREE.BufferGeometry().setFromPoints(points.map(p=>new THREE.Vector3(...p)));
 const line=new THREE.Line(g,new THREE.LineBasicMaterial({color,depthTest:false,transparent:true,opacity:.85}));line.renderOrder=10;bones.add(line);return line;
}
for(const p of fitData.selected.poses){
 for(const name of ['index','middle','ring','pinky','thumb_L','thumb_R']){
  const l=boneLine(p[name].joints,name.startsWith('thumb')?0x9c5d34:0x225e7a);
  l.userData={scale:p.scale,pose:name.startsWith('thumb')?name.at(-1):'GRIP'};
 }
}
for(const m of handMeshes.filter(m=>m.pose==='OPEN')){
 const l=boneLine(m.joints,0x225e7a);l.userData={scale:m.scale,pose:'OPEN'};
}
function marker(point,text,color){
 const canvas=document.createElement('canvas');canvas.width=128;canvas.height=64;
 const ctx=canvas.getContext('2d');ctx.fillStyle=color;ctx.beginPath();ctx.roundRect(0,0,128,64,20);ctx.fill();ctx.font='bold 34px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle='white';ctx.fillText(text,64,34);
 const s=new THREE.Sprite(new THREE.SpriteMaterial({map:new THREE.CanvasTexture(canvas),depthTest:false}));s.position.set(...point);s.scale.set(12,6,1);s.renderOrder=20;markers.add(s);return s;
}
const nominal=fitData.selected.poses.find(p=>Math.abs(p.scale-1)<.001);
for(const [name,finger] of [['V','middle'],['S','ring'],['L','thumb_L'],['R','thumb_R']]){
 const f=nominal[finger];marker(f.contact.map((a,i)=>a+f.normal[i]*12),name,'#23604f');
}
function update(){
 const matchesPose=pose=>pose==='both'||pose===state.pose||(pose==='GRIP'&&state.pose!=='OPEN');
 for(const o of hand.children)o.visible=state.showHand&&Math.abs(o.userData.scale-state.scale)<.001&&matchesPose(o.userData.pose);
 for(const o of bones.children)o.visible=state.showBones&&Math.abs(o.userData.scale-state.scale)<.001&&matchesPose(o.userData.pose);
 for(const o of device.children){
  const n=o.name;o.visible=n!=='PCB_FIXED'||state.pcb;
  let dir=n==='ID_SHELL'?[0,0,0]:n.startsWith('TOP')?[0,1,0]:n.startsWith('SIDE')?[1,0,0]:n==='PALM_PAD'?[0,0,-1]:n.includes('STRAP')?[-1,0,0]:[0,0,0];
  o.position.set(...dir.map(x=>x*state.explode*.6));
  o.material.transparent=state.xray&&n==='ID_SHELL';o.material.opacity=o.material.transparent?.18:1;o.material.depthWrite=!o.material.transparent;
 }
 const p=fitData.selected.poses.find(p=>Math.abs(p.scale-state.scale)<.001);
 $('metrics').textContent=`假设尺度 ${state.scale.toFixed(2)} · 握持上移 ${p.grip_y_mm} mm · ${state.pose==='OPEN'?'展开核对右手':'拇指触 '+state.pose}\n中指/无名指骨长 ${Math.round(70*state.scale)} / ${Math.round(64*state.scale)} mm\nV/S 指尖残差 ${p.middle.tip_error_mm.toFixed(2)} / ${p.ring.tip_error_mm.toFixed(2)} mm\n保留触达残差和接触近似；尚未通过实体舒适度验证。`;
 $('explodeValue').textContent=Math.round(state.explode)+'%';
 renderer.domElement.dataset.modelLoaded='true';
}
function view(v){
 const poses={iso:[215,155,300],front:[25,65,360],side:[350,70,0],top:[25,390,.1],rear:[25,65,-360],close:[135,175,145]};
 camera.position.set(...poses[v]);controls.target.set(v==='close'?0:25,v==='close'?100:66,v==='close'?0:-5);controls.update();
}
for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>view(b.dataset.view);
$('scale').onchange=e=>{state.scale=+e.target.value;update();};
$('pose').onchange=e=>{state.pose=e.target.value;update();};
for(const [id,key] of [['showHand','showHand'],['showBones','showBones'],['xray','xray'],['pcb','pcb']])$(id).onchange=e=>{state[key]=e.target.checked;update();};
$('opacity').oninput=e=>{for(const m of skinMats){m.opacity=+e.target.value/100;m.transparent=m.opacity<1;m.depthWrite=!m.transparent;}};
$('explode').oninput=e=>{state.explode=+e.target.value;update();};
$('labels').onchange=e=>markers.visible=e.target.checked;
$('reset').onclick=()=>{state={scale:1,pose:'L',showHand:true,showBones:false,xray:false,explode:0,pcb:true};$('scale').value='1';$('pose').value='L';for(const id of ['showHand','pcb','labels'])$(id).checked=true;for(const id of ['showBones','xray'])$(id).checked=false;$('explode').value='0';$('opacity').value='100';skinMats.forEach(m=>{m.opacity=1;m.transparent=false;m.depthWrite=true;});markers.visible=true;view('iso');update();};
const ray=new THREE.Raycaster(),mouse=new THREE.Vector2();let down;
renderer.domElement.addEventListener('pointerdown',e=>down=[e.clientX,e.clientY]);
renderer.domElement.addEventListener('pointerup',e=>{
 if(!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>5)return;
 const r=renderer.domElement.getBoundingClientRect();mouse.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);ray.setFromCamera(mouse,camera);
 const hit=ray.intersectObjects(pickable).find(x=>x.object.visible&&x.object.parent.visible);
 if(hit){const m=hit.object.userData;$('inspect').textContent=`${m.label||m.name}\n${m.kind?'CONCEPT ONLY · 右手分段代理':'固定PCB参考 / ID概念实体'}\n${m.note||''}`;}
});
function resize(){const box=$('stage').getBoundingClientRect();renderer.setSize(box.width,box.height);camera.aspect=box.width/box.height;camera.updateProjectionMatrix();}
new ResizeObserver(resize).observe($('stage'));
window.__gripReview={getState:()=>({...state}),getVisibleHandParts:()=>hand.children.filter(o=>o.visible).map(o=>o.name),modelParts:device.children.length,handParts:hand.children.length,fit:fitData.selected,renderer};
view('iso');update();resize();$('loading').textContent=`已载入：${device.children.length} 个装置部件 · 三组右手尺寸 · 单位 mm`;
function frame(){controls.update();renderer.render(scene,camera);requestAnimationFrame(frame);}frame();
