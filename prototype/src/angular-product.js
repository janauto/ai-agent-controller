import * as THREE from 'three';

// Concept reconstruction of the user's angular hand sketch, in millimetres.
// +Z: finger/control face. -Z: fixed palm-support face. All layouts share the
// exact shell, cap and palm geometry; only control assemblies change position.
const TOP_Y = 115.7;
const TOP_SLOPE = .2;
const TOP_NORMAL = new THREE.Vector3(0, 1, -TOP_SLOPE).normalize();
const TOP_ROTATION = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), -Math.atan(TOP_SLOPE));
const KEY_ROTATION = TOP_ROTATION.clone().multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), THREE.MathUtils.degToRad(52)));
const LAYOUTS = {
  reference: { title: 'A · 原位', subtitle: '原位对照', left: [-9, -8], right: [9, 7], voiceY: 94, drawY: 53 },
  compact: { title: 'B · 拇指内收', subtitle: '双键靠近拇指', left: [-7, -6], right: [6, 4], voiceY: 94, drawY: 53 },
  lower: { title: 'C · 后键下移', subtitle: '食指与无名指键下移 6 mm', left: [-9, -8], right: [9, 7], voiceY: 88, drawY: 47 },
};
const THEMES = {
  light: { shell: '#a9adb0', cap: '#bfc2c4', pad: '#343b40', key: '#293137', trim: '#505c65', accent: '#d89b43' },
  graphite: { shell: '#4b555e', cap: '#64707a', pad: '#242c33', key: '#20282f', trim: '#87929b', accent: '#dfaa54' },
  sage: { shell: '#89968d', cap: '#aeb8ad', pad: '#34433b', key: '#2d3c34', trim: '#54665a', accent: '#d7a45a' },
};
// [Y, half width, front Z, rear Z magnitude, planar corner chamfer].
const SHELL_SECTIONS = [
  [0, 17.3, 18.3, 12.3, 1.8], [1.7, 19, 20, 14, 2],
  [74, 19, 20, 14, 2], [83, 20.2, 23.2, 17.2, 2],
  [101, 24.6, 23, 21.7, 2, TOP_SLOPE], [105.3, 26, 23, 23, 2, TOP_SLOPE],
];
const clamp = (v, lo, hi) => THREE.MathUtils.clamp(Number.isFinite(Number(v)) ? Number(v) : 0, lo, hi);

function rectangleCorners(hx, front, rear, chamfer) {
  const c = Math.min(chamfer, hx, (front + rear) / 2);
  return [[-hx+c,-rear],[hx-c,-rear],[hx,-rear+c],[hx,front-c],[hx-c,front],[-hx+c,front],[-hx,front-c],[-hx,-rear+c]];
}

function facetedLoft(sections, slope = 0) {
  const vertices = [], indices = [];
  sections.forEach(([y, hx, front, rear, bevel, sectionSlope = slope]) => {
    rectangleCorners(hx, front, rear, bevel).forEach(([x,z]) => vertices.push(x, y + sectionSlope*z, z));
  });
  for (let r = 0; r < sections.length - 1; r++) for (let i = 0; i < 8; i++) {
    const a = r*8+i, b=r*8+(i+1)%8, c=a+8, d=b+8;
    indices.push(a,c,b,b,c,d);
  }
  for (const [r, reverse] of [[0, true], [sections.length-1, false]]) {
    const section=sections[r], ci=vertices.length/3, cz=(section[2]-section[3])/2;
    vertices.push(0,section[0]+(section[5] ?? slope)*cz,cz);
    for(let i=0;i<8;i++) {
      const a=r*8+i,b=r*8+(i+1)%8;
      indices.push(...(reverse?[ci,a,b]:[ci,b,a]));
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.Float32BufferAttribute(vertices,3)); g.setIndex(indices);
  const flat=g.toNonIndexed(); g.dispose(); flat.computeVertexNormals(); flat.computeBoundingBox(); flat.computeBoundingSphere();
  return flat;
}

function chamferShape(w, h, c) {
  const points=rectangleCorners(w/2,h/2,h/2,c);
  const shape=new THREE.Shape(); shape.moveTo(...points[0]);
  points.slice(1).forEach(p=>shape.lineTo(...p)); shape.closePath(); return shape;
}

function plate(w,h,d,c=.9) {
  const bevel=Math.min(.3,d/4);
  const geometry=new THREE.ExtrudeGeometry(chamferShape(w-2*bevel,h-2*bevel,Math.max(.15,c-bevel)),{
    depth:d-2*bevel, bevelEnabled:true, bevelSize:bevel, bevelThickness:bevel,
    bevelSegments:1, steps:1, curveSegments:1,
  });
  geometry.translate(0,0,-(d-2*bevel)/2); geometry.computeBoundingBox(); return geometry;
}

function frame(w,h,innerW,innerH,d,c=1) {
  const shape=chamferShape(w,h,c), inner=chamferShape(innerW,innerH,Math.max(.2,c-.3));
  shape.holes.push(new THREE.Path(inner.getPoints().reverse()));
  const geometry=new THREE.ExtrudeGeometry(shape,{depth:d,bevelEnabled:false,steps:1,curveSegments:1});
  geometry.translate(0,0,-d/2); return geometry;
}

function rearAt(y) {
  const rearSections=SHELL_SECTIONS.map(s=>[s[0]-(s[5]||0)*s[3],s[3]]);
  for(let i=0;i<rearSections.length-1;i++) {
    const a=rearSections[i],b=rearSections[i+1];
    if(y<=b[0])return THREE.MathUtils.lerp(a[1],b[1],clamp((y-a[0])/(b[0]-a[0]),0,1));
  }
  return rearSections.at(-1)[1];
}

function palmPanel() {
  const rows=[[10,12.4],[12,14.4],[72,14.4],[83,15.1],[91,16.7],[94,14.1]];
  const p=[],ix=[];
  rows.forEach(([y,half])=>p.push(-half,y,-rearAt(y)-.32, half,y,-rearAt(y)-.32));
  for(let i=0;i<rows.length-1;i++){const a=i*2;ix.push(a,a+1,a+2,a+1,a+3,a+2);}
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(p,3));g.setIndex(ix);g.computeVertexNormals();return g;
}

function glyphTexture(text) {
  if(typeof document==='undefined')return null;
  const c=document.createElement('canvas');c.width=c.height=128;const ctx=c.getContext('2d');if(!ctx)return null;
  ctx.font='500 78px Arial, sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle='#edf0f2';ctx.fillText(text,64,67);
  const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return t;
}

export function createAngularProduct(layout = 'reference') {
  const group=new THREE.Group(); group.name='AI-key-ID04-angular-fixed-shell';
  group.userData.units='mm';group.userData.coordinateConvention='+Z finger-control face / -Z palm support';
  const capGroup=new THREE.Group();capGroup.name='fixed-angular-top-assembly';group.add(capGroup);
  const palmGroup=new THREE.Group();palmGroup.name='fixed-angular-palm-assembly';group.add(palmGroup);
  const material=(color,opts={})=>new THREE.MeshPhysicalMaterial({color,roughness:.58,metalness:.12,clearcoat:.13,clearcoatRoughness:.55,...opts});
  const mats={
    shell:material(THEMES.light.shell),cap:material(THEMES.light.cap),
    pad:material(THEMES.light.pad,{roughness:.91,metalness:0,clearcoat:0,side:THREE.DoubleSide}),
    trim:material(THEMES.light.trim,{roughness:.5,metalness:.3}),
    accent:material(THEMES.light.accent,{roughness:.5,metalness:.35}),
    gap:material('#161f26',{roughness:.8,metalness:0}),
    ink:new THREE.MeshBasicMaterial({color:'#e2e9eb',toneMapped:false}),
    led:new THREE.MeshStandardMaterial({color:'#82d3c1',emissive:'#4eaa96',emissiveIntensity:.7}),
  };
  const controls={}, anchors={left:new THREE.Vector3(),right:new THREE.Vector3(),voice:new THREE.Vector3(),draw:new THREE.Vector3(),palm:new THREE.Vector3(0,60,-14.4)};
  const assemblies={},keyMats={},pressed={left:0,right:0,voice:0,draw:0};
  const state={layout:LAYOUTS[layout]?layout:'reference',voiceOffset:0,drawOffset:0,explode:0,theme:'light',xray:false};
  const metadata={
    id:state.layout,title:'',subtitle:'',dim:'约 121 × 52 × 46 mm',dimensions:[121,52,46],
    shellDimensions:[121,52,46],gripDimensions:[38,34],fixedShell:true,
    points:['外壳、顶台与掌侧贴片完全固定','两枚拇指键尺寸均为 16 × 11 mm','仅比较按键位置；不代表已验证的人体工学'],
  };
  function mesh(geometry,mat,parent=group,name='') {const m=new THREE.Mesh(geometry,mat);m.name=name;m.castShadow=true;m.receiveShadow=true;parent.add(m);return m;}
  function line(points,mat,parent,name,closed=false) {
    const geometry=new THREE.BufferGeometry().setFromPoints(points.map(p=>new THREE.Vector3(...p)));
    const obj=closed?new THREE.LineLoop(geometry,mat):new THREE.Line(geometry,mat);obj.name=name;parent.add(obj);return obj;
  }
  const inkLine=new THREE.LineBasicMaterial({color:'#e2e9eb',toneMapped:false});
  const seamLine=new THREE.LineBasicMaterial({color:'#44515b',transparent:true,opacity:.75});
  const shell=mesh(facetedLoft(SHELL_SECTIONS),mats.shell,group,'angular-main-shell');
  shell.userData.fixedEnvelope=true;
  const cap=mesh(facetedLoft([[105.3,26,23,23,2],[115.1,26,23,23,2],[TOP_Y,25.4,22.4,22.4,1.4]],TOP_SLOPE),mats.cap,capGroup,'angular-sloped-top-cap');
  cap.userData.fixedEnvelope=true;
  const pad=mesh(palmPanel(),mats.pad,palmGroup,'angular-fixed-palm-panel');pad.userData.fixedEnvelope=true;
  line(rectangleCorners(26.04,23.04,23.04,2).map(([x,z])=>[x,105.35+TOP_SLOPE*z,z]),seamLine,capGroup,'angular-cap-parting-line',true);

  for(const id of ['left','right']) {
    const assembly=new THREE.Group();assembly.name=`${id}-movable-thumb-assembly`;capGroup.add(assembly);assemblies[id]=assembly;
    const bezel=mesh(frame(17.1,12.1,16.35,11.35,.6,1),mats.gap,assembly,`${id}-thumb-clearance`);
    bezel.rotation.x=-Math.PI/2;bezel.position.y=-.95;
    keyMats[id]=material(THEMES.light.key,{roughness:.63,metalness:.03});
    const geo=plate(16,11,2.2,1.1);geo.rotateX(-Math.PI/2);
    const key=mesh(geo,keyMats[id],assembly,`${id}-thumb-key`);controls[id]=key;key.userData.pressTravel=.6;
    const texture=glyphTexture(id==='left'?'L':'R');
    if(texture){
      const symbol=mesh(new THREE.PlaneGeometry(4.5,4.5),new THREE.MeshBasicMaterial({map:texture,transparent:true,depthWrite:false,toneMapped:false}),key,`${id}-thumb-glyph`);
      symbol.rotation.set(-Math.PI/2,0,Math.PI);symbol.position.y=1.12;symbol.castShadow=false;
    }
    if(id==='left') {
      const tactile=mesh(plate(1.7,.5,.14,.2),mats.ink,key,'near-key-tactile-mark');tactile.rotation.x=-Math.PI/2;tactile.position.set(4.5,1.14,-2.9);tactile.castShadow=false;
    }
  }
  for(const id of ['voice','draw']) {
    const assembly=new THREE.Group();assembly.name=`${id}-movable-back-assembly`;group.add(assembly);assemblies[id]=assembly;
    const height=id==='voice'?15:12;
    const bezel=mesh(frame(24.2,height+2.2,22.5,height+.5,id==='voice'?3.1:1.2,1.6),id==='voice'?mats.gap:mats.accent,assembly,`${id}-back-key-clearance`);
    bezel.position.z=id==='voice'?-2.3:-1.5;
    keyMats[id]=material(THEMES.light.key,{roughness:id==='voice'?.58:.72,metalness:.02});
    const key=mesh(plate(22,height,2.2,1.25),keyMats[id],assembly,id==='voice'?'index-voice-trigger':'ring-finger-draw-key');
    controls[id]=key;key.userData.pressTravel=id==='voice'?.55:.7;
    if(id==='voice') {
      mesh(plate(1.8,3.9,.12,.6),mats.ink,key,'voice-microphone-mark').position.set(0,.7,1.13);
      const arc=Array.from({length:19},(_,i)=>{const a=Math.PI+i/18*Math.PI;return[2.2*Math.cos(a),.25+2.2*Math.sin(a),1.17];});
      line(arc,inkLine,key,'voice-microphone-arc');line([[0,-1.9,1.17],[0,-3.1,1.17],[-1.5,-3.1,1.17],[1.5,-3.1,1.17]],inkLine,key,'voice-microphone-stem');
    }else{
      const loop=Array.from({length:28},(_,i)=>{const a=i/28*Math.PI*2;return[2.7*Math.cos(a),2.3*Math.sin(a),1.17];});
      line(loop,inkLine,key,'draw-circle-mark',true);
    }
  }
  for(const [id,control] of Object.entries(controls))control.traverse(c=>{c.userData.controlId=id;});
  const led=mesh(plate(10,.75,.12,.25),mats.led,capGroup,'angular-status-light');led.position.set(-12,108,23.09);
  for(let i=0;i<4;i++)mesh(plate(.55,1.15,.1,.2),mats.gap,capGroup,'microphone-slot').position.set(9+i*1.5,108,23.07);
  const port=mesh(frame(10.1,4.1,8.3,2.5,.35,1),mats.trim,group,'USB-C-port-rim');port.rotation.x=Math.PI/2;port.position.set(0,-.07,1.5);
  const aperture=mesh(plate(8.2,2.4,.1,.7),mats.gap,group,'USB-C-port-aperture');aperture.rotation.x=Math.PI/2;aperture.position.set(0,-.065,1.5);

  function updatePositions() {
    const selected=LAYOUTS[state.layout];
    capGroup.position.y=state.explode*25;palmGroup.position.z=-state.explode*18;
    for(const id of ['left','right']) {
      const [x,z]=selected[id],assembly=assemblies[id];assembly.position.set(x,TOP_Y+TOP_SLOPE*z+1.8,z);assembly.quaternion.copy(KEY_ROTATION);
      controls[id].position.set(0,-controls[id].userData.pressTravel*pressed[id],0);
      anchors[id].copy(controls[id].position).applyQuaternion(assembly.quaternion).add(assembly.position);anchors[id].y+=capGroup.position.y;
    }
    assemblies.voice.position.set(0,selected.voiceY+state.voiceOffset,25);
    assemblies.draw.position.set(0,selected.drawY+state.drawOffset,22);
    for(const id of ['voice','draw']){controls[id].position.set(0,0,-controls[id].userData.pressTravel*pressed[id]);anchors[id].copy(assemblies[id].position).add(controls[id].position);}
    anchors.palm.set(0,60,-14.4-state.explode*18);
    metadata.id=state.layout;metadata.title=selected.title;metadata.subtitle=selected.subtitle;
    metadata.controlCenters=Object.fromEntries(Object.entries(anchors).filter(([id])=>id!=='palm').map(([id,v])=>[id,v.toArray()]));
    metadata.voiceOffset=state.voiceOffset;metadata.drawOffset=state.drawOffset;
    group.updateMatrixWorld(true);
  }
  function feedback() {
    for(const [id,mat] of Object.entries(keyMats)){mat.emissive.set(id==='draw'?'#b97526':'#53ad9b');mat.emissiveIntensity=pressed[id]*.3;}
    mats.led.color.set(pressed.draw?'#ecc07d':'#82d3c1');mats.led.emissive.set(pressed.draw?'#bd8132':'#4eaa96');
  }
  function setPressed(id,amount=0){if(!(id in pressed))return;pressed[id]=clamp(amount,0,1);updatePositions();feedback();}
  function setVoiceOffset(mm=0){state.voiceOffset=clamp(mm,-10,10);updatePositions();}
  function setDrawOffset(mm=0){state.drawOffset=clamp(mm,-10,10);updatePositions();}
  function setControlLayout(name='reference'){
    const next=typeof name==='string'?name:name?.layout;
    state.layout=LAYOUTS[next]?next:'reference';updatePositions();
  }
  function setTheme(name='light') {
    const alias={dark:'graphite',charcoal:'graphite',warm:'light',white:'light',green:'sage'};
    state.theme=THEMES[name]?name:alias[name]||'light';const t=THEMES[state.theme];
    for(const id of ['shell','cap','pad','trim','accent'])mats[id].color.set(t[id]);
    for(const m of Object.values(keyMats))m.color.set(t.key);feedback();
  }
  function setXray(on=false){state.xray=!!on;for(const m of [mats.shell,mats.cap]){m.transparent=state.xray;m.opacity=state.xray?.22:1;m.depthWrite=!state.xray;m.needsUpdate=true;}}
  function setExplode(value=0){state.explode=clamp(value,0,1);updatePositions();}
  function dispose(){const geometries=new Set(),materials=new Set(),textures=new Set();group.traverse(o=>{if(o.geometry)geometries.add(o.geometry);for(const m of (Array.isArray(o.material)?o.material:[o.material]))if(m){materials.add(m);for(const k of ['map','bumpMap'])if(m[k])textures.add(m[k]);}});geometries.forEach(g=>g.dispose());materials.forEach(m=>m.dispose());textures.forEach(t=>t.dispose());}
  updatePositions();feedback();
  return{group,controls,anchors,metadata,setPressed,setVoiceOffset,setDrawOffset,setControlLayout,setTheme,setXray,setExplode,dispose};
}
