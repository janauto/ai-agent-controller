import * as THREE from 'three';

// Concept surfaces in millimetres. +Z carries the finger controls; -Z supports
// the palm. Dimensions describe these illustrative meshes, not fitted CAD.
// Each section is [height, half width, front Z, rear Z magnitude]. Different
// front/rear curves generate the S handle and pear-shaped palm support without
// adding finger grooves, hard fins, button plinths or an applied top pedestal.
const VARIANTS = {
  pebble: {
    title: 'A · 鹅卵石', subtitle: '连续卵形 · 轻握包覆', dim: '约 120 × 52 × 54 mm',
    points: ['连续卵形承托掌心', '圆肩直接过渡至拇指键', '浅弧按键贴合壳面'],
    profile: [[0,.05,-5,5],[2,11,5,16],[7,17.5,13,22],[16,21,18.5,25.5],[32,23.4,21,27],[53,24.5,21.5,27.4],[73,24.5,21.3,26.7],[94,24.2,24.35,24.2],[105,25.3,25.6,23.7],[110,26,25.8,24],[113.4,25.5,25.3,23.5],[115.5,23,22.5,20.8],[116.7,18,17.5,16],[117.1,.04,.04,.04]],
    voice: [23,18], draw: [22.5,14], palmY: 61, exponent: 2.15,
  },
  arc: {
    title: 'B · 弯弧', subtitle: '柔和 S 形 · 顺势屈指', dim: '约 120 × 51 × 65 mm',
    points: ['下柄向掌内柔和后弯', '虎口过渡宽圆且无台阶', '纵向薄扳机顺指腹弧面'],
    profile: [[0,.05,-23,23],[2,8.5,-14,31],[7,14.7,-4,36.8],[16,17.8,7.5,38.5],[32,19.5,18.2,35],[53,21.6,21.5,28.5],[73,22.8,21.3,22.4],[94,24.4,24.35,20.8],[105,25.5,26.2,22],[110,25.5,26.1,23],[113.4,24.8,25.3,22.7],[115.5,22.5,22.5,20.3],[116.7,17.6,17.5,15.5],[117.1,.04,.04,.04]],
    voice: [20.5,22], draw: [20.5,16], palmY: 52, exponent: 2.08,
  },
  saddle: {
    title: 'C · 掌托', subtitle: '饱满梨形 · 掌根分担', dim: '约 108 × 60 × 60 mm',
    points: ['下掌根宽厚圆润承托', '上肩收窄减轻虎口撑张', '宽大低凸键分散指腹接触'],
    profile: [[12,.05,-8,8],[14,13.2,4,21],[19,22,14,29],[27,27.8,20.3,33.5],[39,29.8,21.3,34],[53,27.4,21.5,30.9],[73,23.6,21.3,25.7],[94,22.8,24.35,22],[105,24.2,25.5,23],[110,24.8,25.8,23.5],[113.4,24.3,25.3,23],[115.5,22,22.5,20.6],[116.7,17.3,17.5,15.9],[117.1,.04,.04,.04]],
    voice: [25,18], draw: [25,15], palmY: 39, exponent: 2.12,
  },
};
const THEMES = {
  light: { shell: '#d5d5c9', pad: '#a9b3a2', key: '#526156', trim: '#3e4a43', accent: '#c49345' },
  graphite: { shell: '#44544d', pad: '#34473b', key: '#273930', trim: '#192c22', accent: '#d4ae6a' },
  sage: { shell: '#b3c3aa', pad: '#8da48b', key: '#4c6752', trim: '#314b3a', accent: '#c59c50' },
};
const TWO_PI = Math.PI * 2;
const clamp = (value, lo, hi) => THREE.MathUtils.clamp(Number.isFinite(Number(value)) ? Number(value) : 0, lo, hi);
const signedPow = (value, exponent) => Math.sign(value) * Math.pow(Math.abs(value), exponent);

function sectionAt(profile, y) {
  if (y <= profile[0][0]) return profile[0].slice(1);
  if (y >= profile.at(-1)[0]) return profile.at(-1).slice(1);
  let index = 0;
  while (profile[index + 1][0] < y) index++;
  const a = profile[index], b = profile[index + 1];
  const previous = profile[Math.max(0, index - 1)], next = profile[Math.min(profile.length - 1, index + 2)];
  const span = b[0] - a[0], t = (y - a[0]) / span;
  const values = [1, 2, 3].map(k => {
    const m0 = (b[k] - previous[k]) / (b[0] - previous[0]);
    const m1 = (next[k] - a[k]) / (next[0] - a[0]);
    return (2*t*t*t-3*t*t+1)*a[k]+(t*t*t-2*t*t+t)*span*m0
      +(-2*t*t*t+3*t*t)*b[k]+(t*t*t-t*t)*span*m1;
  });
  values[0] = Math.max(.025, values[0]);
  return values;
}

function makeGeometry(positions, indices, uvs) {
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  if (uvs) geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices); geometry.computeVertexNormals();
  geometry.computeBoundingBox(); geometry.computeBoundingSphere();
  return geometry;
}

function surfaceFactory(variant) {
  const { profile, exponent } = variant;
  function shellPoint(y, angle, offset = 0) {
    const [rx, front, rear] = sectionAt(profile, y);
    const center = (front - rear) / 2, depth = Math.max(.025, (front + rear) / 2);
    const x = (rx + offset) * signedPow(Math.cos(angle), 2 / exponent);
    const z = center + (depth + offset) * signedPow(Math.sin(angle), 2 / exponent);
    return new THREE.Vector3(x, y + .18 * z * THREE.MathUtils.smoothstep(y, 100, 110), z);
  }
  function frontZ(x, y) {
    const [rx, front, rear] = sectionAt(profile, y);
    const center = (front - rear) / 2, depth = Math.max(.025, (front + rear) / 2);
    return center + depth * Math.pow(Math.max(0, 1 - Math.pow(Math.min(.999, Math.abs(x) / rx), exponent)), 1 / exponent);
  }
  function topY(x, z) {
    let lower = 110, upper = 117.1;
    for (let n = 0; n < 24; n++) {
      const y = (lower + upper) / 2;
      const [rx, front, rear] = sectionAt(profile, y);
      const center = (front - rear) / 2, depth = Math.max(.025, (front + rear) / 2);
      const radius = Math.pow(Math.abs(x) / rx, exponent) + Math.pow(Math.abs(z - center) / depth, exponent);
      if (radius < 1) lower = y; else upper = y;
    }
    return (lower + upper) / 2 + .18 * z;
  }
  return { shellPoint, frontZ, topY, low: profile[0][0], high: profile.at(-1)[0] };
}

function shellGeometry(surface) {
  const rows = 170, sides = 100, positions = [], indices = [], uvs = [];
  for (let row = 0; row <= rows; row++) {
    // Extra cap samples avoid visibly pinched poles and retain the curved deck.
    const t = row / rows, y = surface.low + (surface.high-surface.low) * (.5 - .5 * Math.cos(Math.PI * t));
    for (let col = 0; col <= sides; col++) {
      const p = surface.shellPoint(y, col / sides * TWO_PI);
      positions.push(p.x,p.y,p.z); uvs.push(col/sides,t);
      if (row < rows && col < sides) {
        const a = row*(sides+1)+col,b=a+sides+1;
        indices.push(a,b,a+1,a+1,b,b+1);
      }
    }
  }
  for(const [row,y,reverse] of [[0,surface.low,true],[rows,surface.high,false]]) {
    const center=positions.length/3,p=surface.shellPoint(y,0);positions.push(0,p.y,p.z);uvs.push(.5,.5);
    for(let col=0;col<sides;col++){const a=row*(sides+1)+col;indices.push(...(reverse?[center,a,a+1]:[center,a+1,a]));}
  }
  const geometry = makeGeometry(positions,indices,uvs);
  const normals = geometry.attributes.normal;
  for(let row=0;row<=rows;row++) {
    const a=row*(sides+1),b=a+sides;
    const n=new THREE.Vector3().fromBufferAttribute(normals,a).add(new THREE.Vector3().fromBufferAttribute(normals,b)).normalize();
    normals.setXYZ(a,n.x,n.y,n.z); normals.setXYZ(b,n.x,n.y,n.z);
  }
  return geometry;
}

// A thin closed curved inlay. The outward face follows the actual shell rather
// than sitting on a separate block. A rounded superellipse has no corner peaks.
function inlayGeometry(width, height, project, thickness=.8, exponent=2.8) {
  const rings=14,sides=80,positions=[],indices=[];
  for(let layer=0;layer<2;layer++) {
    const face=layer===0?0:-thickness;
    const center=project(0,0,face); positions.push(center.x,center.y,center.z);
    for(let row=1;row<=rings;row++) {
      const r=row/rings;
      for(let col=0;col<sides;col++) {
        const angle=col/sides*TWO_PI;
        const u=width/2*r*signedPow(Math.cos(angle),2/exponent);
        const v=height/2*r*signedPow(Math.sin(angle),2/exponent);
        const p=project(u,v,face);positions.push(p.x,p.y,p.z);
      }
    }
  }
  const count=1+rings*sides;
  for(let layer=0;layer<2;layer++) {
    const base=layer*count;
    const face=(a,b,c)=>indices.push(...(layer===0?[a,b,c]:[a,c,b]));
    for(let col=0;col<sides;col++)face(base,base+1+col,base+1+(col+1)%sides);
    for(let row=0;row<rings-1;row++)for(let col=0;col<sides;col++) {
      const a=base+1+row*sides+col,b=base+1+row*sides+(col+1)%sides,c=a+sides,d=b+sides;
      face(a,c,b);face(b,c,d);
    }
  }
  for(let col=0;col<sides;col++) {
    const a=1+(rings-1)*sides+col,b=1+(rings-1)*sides+(col+1)%sides;
    indices.push(a,a+count,b,b,a+count,b+count);
  }
  return makeGeometry(positions,indices);
}

function palmGeometry(surface) {
  const rows=85,columns=42,positions=[],indices=[],uvs=[];
  for(let row=0;row<=rows;row++) {
    const t=row/rows,start=Math.max(10,surface.low+2),y=start+(101-start)*t;
    const halfAngle=.012+1.05*Math.pow(Math.sin(Math.PI*t),.43);
    for(let col=0;col<=columns;col++) {
      const angle=-Math.PI/2+(col/columns*2-1)*halfAngle;
      const edge=1-Math.pow(Math.abs(col/columns*2-1),8);
      const p=surface.shellPoint(y,angle,.04+.24*edge*Math.sin(Math.PI*t));
      positions.push(p.x,p.y,p.z);uvs.push(col/columns,t*2);
      if(row<rows&&col<columns) {
        const a=row*(columns+1)+col,b=a+columns+1;
        indices.push(a,b,a+1,a+1,b,b+1);
      }
    }
  }
  return makeGeometry(positions,indices,uvs);
}

function microGrain() {
  const data=new Uint8Array(64*64*4);let seed=13647;
  for(let n=0;n<64*64;n++) {seed=(Math.imul(seed,1664525)+1013904223)>>>0;const shade=110+seed%110;data.set([shade,shade,shade,255],n*4);}
  const texture=new THREE.DataTexture(data,64,64,THREE.RGBAFormat);
  texture.wrapS=texture.wrapT=THREE.RepeatWrapping;texture.magFilter=THREE.LinearFilter;
  texture.minFilter=THREE.LinearMipmapLinearFilter;texture.generateMipmaps=true;texture.needsUpdate=true;return texture;
}

function symbolTexture(symbol) {
  if(typeof document==='undefined')return null;
  const canvas=document.createElement('canvas');canvas.width=canvas.height=128;
  const ctx=canvas.getContext('2d');if(!ctx)return null;
  ctx.fillStyle='#e3e9dd';ctx.strokeStyle='#e3e9dd';ctx.lineWidth=5;ctx.lineCap='round';
  if(symbol==='L'||symbol==='R') {
    ctx.font='500 72px Arial';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(symbol,64,69);
  } else if(symbol==='voice') {
    ctx.beginPath();ctx.roundRect(52,30,24,47,12);ctx.fill();
    ctx.beginPath();ctx.arc(64,63,25,0,Math.PI);ctx.stroke();
    ctx.beginPath();ctx.moveTo(64,88);ctx.lineTo(64,101);ctx.moveTo(49,101);ctx.lineTo(79,101);ctx.stroke();
  } else {ctx.beginPath();ctx.ellipse(64,65,34,29,-.16,0,TWO_PI);ctx.stroke();}
  const texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace;return texture;
}

export const ERGONOMIC_VARIANTS=Object.fromEntries(Object.entries(VARIANTS).map(([id,v])=>[id,{id,title:v.title,subtitle:v.subtitle,dim:v.dim,points:[...v.points]}]));

export function createErgonomicProduct(variant='pebble') {
  if(!VARIANTS[variant])variant='pebble';
  const config=VARIANTS[variant],surface=surfaceFactory(config),group=new THREE.Group();
  group.name=`AI-key-ID03-${variant}`;group.userData.units='mm';group.userData.variant=variant;
  group.userData.coordinateConvention='+Z finger controls / -Z fixed palm support';
  const top=new THREE.Group(),pad=new THREE.Group(),drawFrame=new THREE.Group();
  top.name='flush-thumb-inlays';pad.name='continuous-soft-palm-skin';drawFrame.name='draw-clearance';
  group.add(top,pad,drawFrame);
  const grain=microGrain(),material=(color,extra={})=>new THREE.MeshPhysicalMaterial({color,roughness:.76,metalness:0,clearcoat:.06,clearcoatRoughness:.8,...extra});
  const mats={shell:material(THEMES.light.shell),pad:material(THEMES.light.pad,{roughness:.94,bumpMap:grain,bumpScale:.045,side:THREE.DoubleSide}),trim:material(THEMES.light.trim),accent:material(THEMES.light.accent),ink:new THREE.MeshBasicMaterial({color:'#dfe6d9'}),led:new THREE.MeshStandardMaterial({color:'#83d6bd',emissive:'#3e9e7c',emissiveIntensity:.3})};
  const keys={},controls={},anchors={},bases={},normals={},gapBases={};
  const pressed={left:0,right:0,voice:0,draw:0};
  const state={drawOffset:0,explode:0,theme:'light'};
  function mesh(geometry,mat,parent=group,name='') {const result=new THREE.Mesh(geometry,mat);result.name=name;result.castShadow=true;result.receiveShadow=true;parent.add(result);return result;}
  mesh(shellGeometry(surface),mats.shell,group,'single-continuous-round-shell');
  mesh(palmGeometry(surface),mats.pad,pad,'flush-soft-touch-palm-inlay');

  function addControl(id,width,height,x,y,z,isTop=false) {
    const parent=isTop?top:group;
    const center=isTop?new THREE.Vector3(x,surface.topY(x,z)+.65,z):new THREE.Vector3(x,y,surface.frontZ(x,y)+.65);
    const project=(u,v,offset)=>isTop
      ?new THREE.Vector3(u,surface.topY(x+u,z-v)+.65+offset-center.y,-v)
      :new THREE.Vector3(u,v,surface.frontZ(x+u,y+v)+.65+offset-center.z);
    // Mapping -v to Z preserves +Y face normals on the slanted top deck.
    const gapProject=(u,v,offset)=>project(u,v,offset-.35);
    const gap=mesh(inlayGeometry(width+.85,height+.85,gapProject,.65),id==='draw'?mats.accent:mats.trim,id==='draw'?drawFrame:parent,`${id}-flush-clearance`);
    gap.position.copy(center);gapBases[id]=gap;
    keys[id]=material(THEMES.light.key,{roughness:.71});
    const key=mesh(inlayGeometry(width,height,project,.95),keys[id],parent,`${id}-curved-inlay`);
    key.position.copy(center);bases[id]=center.clone();anchors[id]=center.clone();
    controls[id]=key;key.userData.controlId=id;key.userData.pressTravel=isTop?.55:id==='voice'?.65:.5;
    if(isTop) {
      const dyx=(surface.topY(x+.05,z)-surface.topY(x-.05,z))/.1;
      const dyz=(surface.topY(x,z+.05)-surface.topY(x,z-.05))/.1;
      normals[id]=new THREE.Vector3(-dyx,1,-dyz).normalize();
    } else {
      const dzx=(surface.frontZ(x+.05,y)-surface.frontZ(x-.05,y))/.1;
      const dzy=(surface.frontZ(x,y+.05)-surface.frontZ(x,y-.05))/.1;
      normals[id]=new THREE.Vector3(-dzx,-dzy,1).normalize();
    }
    const texture=symbolTexture(id==='left'?'L':id==='right'?'R':id);
    if(texture) {
      const icon=new THREE.Mesh(new THREE.PlaneGeometry(isTop?5.3:6.2,isTop?5.3:6.2),new THREE.MeshBasicMaterial({map:texture,transparent:true,depthWrite:false,toneMapped:false}));
      icon.quaternion.setFromUnitVectors(new THREE.Vector3(0,0,1),normals[id]);
      if(isTop)icon.rotateZ(Math.PI);
      icon.position.copy(normals[id]).multiplyScalar(.1);icon.userData.controlId=id;
      icon.name=`${id}-symbol`;key.add(icon);
    }
  }
  addControl('left',22,17,-9,116,-8,true);
  addControl('right',18.6,15,9,119,7,true);
  addControl('voice',...config.voice,0,94,25);
  addControl('draw',...config.draw,0,53,22);
  const palmBase=surface.shellPoint(config.palmY,-Math.PI/2,.3);
  anchors.palm=palmBase.clone();
  // A tiny flush status dot replaces a raised light bar at the index knuckle.
  const led=mesh(new THREE.SphereGeometry(.75,16,12),mats.led,group,'flush-status-dot');
  led.scale.z=.25;led.position.set(0,106.5,surface.frontZ(0,106.5)+.05);

  function regenerateDraw() {
    const id='draw',centerY=53+state.drawOffset,centerZ=surface.frontZ(0,centerY)+.65;
    const project=(u,v,offset)=>new THREE.Vector3(u,v,surface.frontZ(u,centerY+v)+.65+offset-centerZ);
    controls.draw.geometry.dispose();controls.draw.geometry=inlayGeometry(...config.draw,project,.95);
    gapBases.draw.geometry.dispose();gapBases.draw.geometry=inlayGeometry(config.draw[0]+.85,config.draw[1]+.85,(u,v,o)=>project(u,v,o-.35),.65);
    bases.draw.set(0,centerY,centerZ);gapBases.draw.position.copy(bases.draw);
    const dzy=(surface.frontZ(0,centerY+.05)-surface.frontZ(0,centerY-.05))/.1;
    normals.draw.set(0,-dzy,1).normalize();
    const icon=controls.draw.children[0];if(icon){icon.quaternion.setFromUnitVectors(new THREE.Vector3(0,0,1),normals.draw);icon.position.copy(normals.draw).multiplyScalar(.1);}
  }
  function update() {
    top.position.y=state.explode*22;pad.position.z=-state.explode*16;
    for(const id of Object.keys(controls)) {
      controls[id].position.copy(bases[id]).addScaledVector(normals[id],-controls[id].userData.pressTravel*pressed[id]);
      anchors[id].copy(controls[id].position);
      if(id==='left'||id==='right')anchors[id].y+=top.position.y;
      keys[id].emissive.set(id==='draw'?'#ae7425':'#448b70');keys[id].emissiveIntensity=pressed[id]*.24;
    }
    anchors.palm.copy(palmBase).add(new THREE.Vector3(0,0,-state.explode*16));
    mats.led.emissiveIntensity=.3+Math.max(pressed.voice,pressed.draw)*.6;
    group.updateMatrixWorld(true);
  }
  function setPressed(id,amount=0) {if(!(id in pressed))return;pressed[id]=clamp(amount,0,1);update();}
  function setDrawOffset(mm=0) {state.drawOffset=clamp(mm,-10,10);regenerateDraw();update();}
  function setTheme(name='light') {
    const aliases={dark:'graphite',charcoal:'graphite',white:'light',warm:'light',stone:'light',green:'sage'};
    state.theme=THEMES[name]?name:aliases[name]||'light';const colors=THEMES[state.theme];
    for(const id of ['shell','pad','trim','accent'])mats[id].color.set(colors[id]);
    for(const key of Object.values(keys))key.color.set(colors.key);update();
  }
  function setXray(on=false) {mats.shell.transparent=!!on;mats.shell.opacity=on?.22:1;mats.shell.depthWrite=!on;mats.shell.needsUpdate=true;}
  function setExplode(amount=0) {state.explode=clamp(amount,0,1);update();}
  function dispose() {
    const materials=new Set(),textures=new Set();group.traverse(node=>{if(node.geometry)node.geometry.dispose();if(node.material)(Array.isArray(node.material)?node.material:[node.material]).forEach(mat=>materials.add(mat));});
    for(const mat of materials){for(const value of Object.values(mat))if(value?.isTexture)textures.add(value);mat.dispose();}for(const texture of textures)texture.dispose();
  }
  update();
  const size=new THREE.Box3().setFromObject(group).getSize(new THREE.Vector3());
  const dimensions=[size.y,size.x,size.z].map(value=>Math.round(value));
  const metadata={...ERGONOMIC_VARIANTS[variant],dimensions,dim:`约 ${dimensions.join(' × ')} mm`,anchors:Object.fromEntries(Object.entries(anchors).map(([id,p])=>[id,p.toArray()])),contactAnchors:{thumb:anchors.left.toArray(),index:anchors.voice.toArray(),ring:anchors.draw.toArray(),palm:anchors.palm.toArray()},conceptOnly:true};
  group.userData.metadata=metadata;
  return {group,controls,anchors,metadata,setPressed,setDrawOffset,setTheme,setXray,setExplode,dispose};
}
