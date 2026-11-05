import * as THREE from 'three';
import {createInternalStack, BACK_KEY_STANDARD} from './internal-stack.js';

// ID-05: consistent concept reconstruction of the user's supplied six-view image.
// Units mm. +Z points toward the hanging trigger; -Z is the palm-support side.
// Layouts change controls only. Shell, cap, grip inlays and strap are identical.
const PROFILE = [
 [0,15.7,11.5,16.8],[1,18,14,19],[3,19.7,16,21],[7,20.5,17,22],
 [17,20.3,16.2,22.3],[32,19.2,14.4,22.5],[48,17.9,13.8,21.3],
 [62,16.7,12.6,19.4],[74,15.4,7.8,17.5],[82,16.4,8.7,17.3],
 [90,19,13,18.5],[98,22.4,19.6,21.1],[103.7,24.5,22.8,22.8],
];
const TOP_Y=109.8, TOP_SLOPE=-.2, TOP_NORMAL=new THREE.Vector3(0,1,.2).normalize();
const TOP_ROTATION=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1,0,0),Math.atan(.2));
const KEY_ROTATION=TOP_ROTATION.clone().multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,1,0),THREE.MathUtils.degToRad(-43)));
const LAYOUTS={
 reference:{title:'A · 按图原位',subtitle:'六视图外观基准',left:[-8.5,8],right:[8.5,-10],voiceY:94,drawY:44,drawFront:false},
 compact:{title:'B · 拇指微收',subtitle:'双键沿连线各内收 1 mm',left:[-7.8135,7.2729],right:[7.8135,-9.2729],voiceY:94,drawY:44,drawFront:false},
 lower:{title:'C · 背键对比',subtitle:'语音下移 4 mm；绘图移至指腹面并下移 4 mm',left:[-8.5,8],right:[8.5,-10],voiceY:90,drawY:40,drawFront:true},
};
const THEMES={
 light:{shell:'#bebcb3',cap:'#d1cec5',pad:'#363c3d',key:'#414647',trim:'#626969',accent:'#d8a348'},
 graphite:{shell:'#535a5b',cap:'#6a7172',pad:'#252c2e',key:'#292f30',trim:'#98a1a1',accent:'#dfb05a'},
 sage:{shell:'#a1aea2',cap:'#bec6b8',pad:'#36483e',key:'#405447',trim:'#62796c',accent:'#d8aa58'},
};
const clamp=(v,lo,hi)=>THREE.MathUtils.clamp(Number.isFinite(Number(v))?Number(v):0,lo,hi);
const pow=(v,e)=>Math.sign(v)*Math.pow(Math.abs(v),e);
// The source top view is an offset egg / soft triangular deck, rather than a
// symmetric rounded rectangle. Sample its four broad Bézier boundary arcs.
const CAP_CURVE=new THREE.Shape();
CAP_CURVE.moveTo(7,-23);CAP_CURVE.bezierCurveTo(18,-23,26,-12,26,0);
CAP_CURVE.bezierCurveTo(26,12,17,23,2,23);
CAP_CURVE.bezierCurveTo(-12,23,-26,14,-26,2);
CAP_CURVE.bezierCurveTo(-26,-8,-7,-23,7,-23);
const CAP_BOUNDARY=CAP_CURVE.getSpacedPoints(384),CAP_CACHE=new Map();
function capUnit(angle){
 const key=angle.toFixed(7);if(CAP_CACHE.has(key))return CAP_CACHE.get(key);
 const dx=Math.cos(angle),dz=Math.sin(angle);let radius=0;
 for(let i=0;i<CAP_BOUNDARY.length-1;i++){
   const a=CAP_BOUNDARY[i],b=CAP_BOUNDARY[i+1],ex=b.x-a.x,ez=b.y-a.y,den=dx*ez-dz*ex;
   if(Math.abs(den)<1e-10)continue;
   const r=(a.x*ez-a.y*ex)/den,u=(a.x*dz-a.y*dx)/den;
   if(r>0&&u>=-1e-8&&u<=1+1e-8)radius=Math.max(radius,r);
 }
 const result=[dx*radius/26,dz*radius/23];CAP_CACHE.set(key,result);return result;
}

function section(y){
 if(y<=PROFILE[0][0])return PROFILE[0].slice(1);if(y>=PROFILE.at(-1)[0])return PROFILE.at(-1).slice(1);
 let i=0;while(PROFILE[i+1][0]<y)i++;
 const a=PROFILE[i],b=PROFILE[i+1],prev=PROFILE[Math.max(0,i-1)],next=PROFILE[Math.min(PROFILE.length-1,i+2)],span=b[0]-a[0],t=(y-a[0])/span;
 return [1,2,3].map(k=>{const m0=(b[k]-prev[k])/(b[0]-prev[0]),m1=(next[k]-a[k])/(next[0]-a[0]);return(2*t*t*t-3*t*t+1)*a[k]+(t*t*t-2*t*t+t)*span*m0+(-2*t*t*t+3*t*t)*b[k]+(t*t*t-t*t)*span*m1;});
}
function surface(y,angle,offset=0){
 const [rx,front,rear]=section(y),cz=(front-rear)/2,rz=(front+rear)/2;
 let x=(rx+offset)*pow(Math.cos(angle),.86),z=cz+(rz+offset)*pow(Math.sin(angle),.86);
 const blend=THREE.MathUtils.smoothstep(y,89,103.7);if(blend>0){const u=capUnit(angle);x=THREE.MathUtils.lerp(x,(rx+offset)*u[0],blend);z=THREE.MathUtils.lerp(z,cz+(rz+offset)*u[1],blend);}
 return new THREE.Vector3(x,y+TOP_SLOPE*z*THREE.MathUtils.smoothstep(y,92,103.7),z);
}
function surfaceNormal(y,angle){
 const tangentY=surface(y+.015,angle).sub(surface(y-.015,angle));
 const tangentA=surface(y,angle+.002).sub(surface(y,angle-.002));
 return tangentY.cross(tangentA).normalize();
}
function geometry(positions,indices,uvs){
 const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));if(uvs)g.setAttribute('uv',new THREE.Float32BufferAttribute(uvs,2));g.setIndex(indices);g.computeVertexNormals();g.computeBoundingBox();g.computeBoundingSphere();return g;
}
function smoothSeam(g,rows,sides){const normals=g.attributes.normal;for(let row=0;row<=rows;row++){const a=row*(sides+1),b=a+sides,n=new THREE.Vector3().fromBufferAttribute(normals,a).add(new THREE.Vector3().fromBufferAttribute(normals,b)).normalize();normals.setXYZ(a,n.x,n.y,n.z);normals.setXYZ(b,n.x,n.y,n.z);}}
function shellGeometry(holes=null){
 const rows=155,sides=88,p=[],ix=[],uv=[];
 for(let j=0;j<=rows;j++){const y=103.7*j/rows;for(let i=0;i<=sides;i++){const v=surface(y,i/sides*Math.PI*2);p.push(...v.toArray());uv.push(i/sides,j/rows);if(j<rows&&i<sides){const a=j*(sides+1)+i,b=a+sides+1;ix.push(a,b,a+1,a+1,b,b+1);}}}
 // A coarse opening under each custom keycap; the closed external surface is
 // retained separately for space-budget checks, not shown as a second shell.
 if(holes){const inside=(index,slot)=>{const x=Math.abs(p[index*3]),y=Math.abs(p[index*3+1]-slot.y);if(p[index*3+2]<0||x>slot.w/2||y>slot.h/2)return false;return Math.max(x-(slot.w/2-slot.r),0)**2+Math.max(y-(slot.h/2-slot.r),0)**2<=slot.r**2;};const kept=[];for(let i=0;i<ix.length;i+=3){const tri=ix.slice(i,i+3);if(!holes.some(slot=>tri.every(index=>inside(index,slot))))kept.push(...tri);}ix.length=0;ix.push(...kept);}
 for(const [row,y,reverse] of [[0,0,true],[rows,103.7,false]]){const [rx,f,r]=section(y),cz=(f-r)/2,c=p.length/3;p.push(0,y+TOP_SLOPE*cz*THREE.MathUtils.smoothstep(y,92,103.7),cz);uv.push(.5,.5);for(let i=0;i<sides;i++){const a=row*(sides+1)+i;ix.push(...(reverse?[c,a,a+1]:[c,a+1,a]));}}
 const g=geometry(p,ix,uv);smoothSeam(g,rows,sides);return g;
}
function capGeometry(){
 const rings=[[103.7,24.5,22.8],[104.5,25.55,23],[106.2,26,23],[108.1,25.85,22.85],[109.25,25.15,22.2],[109.8,24.5,21.7]],sides=88,p=[],ix=[],uv=[];
 rings.forEach(([y,rx,rz],j)=>{for(let i=0;i<=sides;i++){const a=i/sides*Math.PI*2,u=capUnit(a),x=rx*u[0],z=rz*u[1];p.push(x,y+TOP_SLOPE*z,z);uv.push(i/sides,j/(rings.length-1));if(j<rings.length-1&&i<sides){const q=j*(sides+1)+i,b=q+sides+1;ix.push(q,b,q+1,q+1,b,b+1);}}});
 for(const [row,rev]of[[0,true],[rings.length-1,false]]){const c=p.length/3;p.push(0,rings[row][0],0);uv.push(.5,.5);for(let i=0;i<sides;i++){const a=row*(sides+1)+i;ix.push(...(rev?[c,a,a+1]:[c,a+1,a]));}}
 const g=geometry(p,ix,uv);smoothSeam(g,rings.length-1,sides);return g;
}
function roundedShape(w,h,r){const x=-w/2,y=-h/2,c=Math.min(r,w/2,h/2),s=new THREE.Shape();s.moveTo(x+c,y);s.lineTo(x+w-c,y);s.quadraticCurveTo(x+w,y,x+w,y+c);s.lineTo(x+w,y+h-c);s.quadraticCurveTo(x+w,y+h,x+w-c,y+h);s.lineTo(x+c,y+h);s.quadraticCurveTo(x,y+h,x,y+h-c);s.lineTo(x,y+c);s.quadraticCurveTo(x,y,x+c,y);return s;}
function plate(w,h,d,r=4){const b=Math.min(.4,d*.18),depth=d-2*b,g=new THREE.ExtrudeGeometry(roundedShape(w-2*b,h-2*b,Math.max(.4,r-b)),{depth,bevelEnabled:true,bevelSize:b,bevelThickness:b,bevelSegments:3,curveSegments:12,steps:1});g.translate(0,0,-depth/2);return g;}
function frame(w,h,iw,ih,d,r){const s=roundedShape(w,h,r),hole=roundedShape(iw,ih,Math.max(.8,r-(w-iw)/2));s.holes.push(new THREE.Path(hole.getPoints(32).reverse()));const g=new THREE.ExtrudeGeometry(s,{depth:d,bevelEnabled:false,curveSegments:16,steps:1});g.translate(0,0,-d/2);return g;}
function frontSample(x,y){
 let py=y,angle=Math.PI/2,point;
 for(let step=0;step<5;step++){let lo=0,hi=Math.PI;for(let i=0;i<24;i++){angle=(lo+hi)/2;if(surface(py,angle).x>x)lo=angle;else hi=angle;}point=surface(py,angle);py+=y-point.y;}
 return{point,normal:surfaceNormal(py,angle)};
}
function skinKeyGeometry(w,h,y,protrusion,thickness=.9){
 const shape=roundedShape(w,h,Math.min(w,h)*.3),contour=shape.getSpacedPoints(72).slice(0,-1);if(THREE.ShapeUtils.isClockWise(contour))contour.reverse();
 const center=frontSample(0,y),origin=center.point.clone().add(new THREE.Vector3(0,0,protrusion)),q=new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0,0,1),center.normal),inverse=q.clone().invert();
 const p=[],ix=[],uv=[],rings=8,sides=contour.length;
 for(let layer=0;layer<2;layer++){p.push(0,0,layer===0?0:-thickness);uv.push(.5,.5);for(let row=1;row<=rings;row++)for(const v of contour){const t=row/rings,x=v.x*t,yy=v.y*t,sample=frontSample(x,y+yy).point;sample.z+=protrusion;sample.sub(origin).applyQuaternion(inverse);sample.z-=layer===0?0:thickness;p.push(...sample.toArray());uv.push(x/w+.5,yy/h+.5);}}
 const count=1+rings*sides;for(let layer=0;layer<2;layer++){const base=layer*count,face=(a,b,c)=>ix.push(...(layer===0?[a,b,c]:[a,c,b]));for(let i=0;i<sides;i++)face(base,base+1+i,base+1+(i+1)%sides);for(let row=0;row<rings-1;row++)for(let i=0;i<sides;i++){const a=base+1+row*sides+i,b=base+1+row*sides+(i+1)%sides;face(a,a+sides,b);face(b,a+sides,b+sides);}}
 for(let i=0;i<sides;i++){const a=1+(rings-1)*sides+i,b=1+(rings-1)*sides+(i+1)%sides;ix.push(a,a+count,b,b,a+count,b+count);}return geometry(p,ix,uv);
}
function thumbContour(id,w,h){
 const s=new THREE.Shape();
 if(id==='left'){
   s.moveTo(-.27,.49);s.bezierCurveTo(-.04,.56,.37,.40,.47,.17);
   s.bezierCurveTo(.56,-.06,.37,-.43,.10,-.49);
   s.bezierCurveTo(-.17,-.55,-.46,-.32,-.49,-.07);
   s.bezierCurveTo(-.54,.18,-.46,.40,-.27,.49);
 }else{
   s.moveTo(-.25,.50);s.bezierCurveTo(.03,.48,.47,.17,.49,-.07);
   s.bezierCurveTo(.50,-.30,.15,-.49,-.10,-.49);
   s.bezierCurveTo(-.34,-.50,-.51,-.23,-.49,.02);
   s.bezierCurveTo(-.47,.24,-.43,.49,-.25,.50);
 }
 let pts=s.getSpacedPoints(112).slice(0,-1),box=new THREE.Box2().setFromPoints(pts),size=box.getSize(new THREE.Vector2()),center=box.getCenter(new THREE.Vector2());
 pts=pts.map(p=>new THREE.Vector2((p.x-center.x)/size.x*w,(p.y-center.y)/size.y*h));
 if(THREE.ShapeUtils.isClockWise(pts))pts.reverse();return pts;
}
function thumbFrame(id,w,h){
 const make=(ww,hh)=>{const points=thumbContour(id,ww,hh),s=new THREE.Shape();s.moveTo(points[0].x,points[0].y);points.slice(1).forEach(p=>s.lineTo(p.x,p.y));s.closePath();return s;};
 const s=make(w+.9,h+.9),hole=make(w+.12,h+.12);s.holes.push(new THREE.Path(hole.getPoints().reverse()));
 const g=new THREE.ExtrudeGeometry(s,{depth:.5,bevelEnabled:false,steps:1});g.translate(0,0,-.25);return g;
}
function thumbKeyGeometry(id,w,h){
 const contour=thumbContour(id,w,h),sides=contour.length,rings=16,p=[],ix=[],uv=[];
 for(let layer=0;layer<2;layer++){
   p.push(0,0,layer===0?1.2:-.95);uv.push(.5,.5);
   for(let row=1;row<=rings;row++)for(let i=0;i<sides;i++){
     const r=row/rings,x=contour[i].x*r,y=contour[i].y*r,z=layer===0?1.2-.0023*x*x-.004*y*y-.20*r**8:-.95+.05*r*r;
     p.push(x,y,z);uv.push(x/w+.5,y/h+.5);
   }
 }
 const count=1+rings*sides;
 for(let layer=0;layer<2;layer++){
   const base=layer*count,face=(a,b,c)=>ix.push(...(layer===0?[a,b,c]:[a,c,b]));
   for(let i=0;i<sides;i++)face(base,base+1+i,base+1+(i+1)%sides);
   for(let row=0;row<rings-1;row++)for(let i=0;i<sides;i++){const a=base+1+row*sides+i,b=base+1+row*sides+(i+1)%sides,c=a+sides,d=b+sides;face(a,c,b);face(b,c,d);}
 }
 for(let i=0;i<sides;i++){const a=1+(rings-1)*sides+i,b=1+(rings-1)*sides+(i+1)%sides;ix.push(a,a+count,b,b,a+count,b+count);}
 const g=geometry(p,ix,uv);g.rotateX(-Math.PI/2);return g;
}

function texture(woven=false){const n=128,data=new Uint8Array(n*n*4);let seed=37417;for(let y=0;y<n;y++)for(let x=0;x<n;x++){seed=(Math.imul(seed,1664525)+1013904223)>>>0;const weave=woven?((Math.floor((x+y)/4)+Math.floor((x-y+n)/4))%2)*65:0;const value=110+(seed%65)+weave;data.set([value,value,value,255],(y*n+x)*4);}const t=new THREE.DataTexture(data,n,n,THREE.RGBAFormat);t.wrapS=t.wrapT=THREE.RepeatWrapping;t.minFilter=THREE.LinearMipmapLinearFilter;t.magFilter=THREE.LinearFilter;t.generateMipmaps=true;t.repeat.set(woven?1:2,woven?3:4);t.needsUpdate=true;return t;}
function inlay(centerAngle,start,end,maxAngle){
 const rows=65,cols=34,p=[],ix=[],uv=[];
 for(let j=0;j<=rows;j++){const t=j/rows,y=start+(end-start)*(1-Math.cos(Math.PI*t))/2,half=.025+maxAngle*Math.sin(Math.PI*t)*(1.12-.24*t);for(let i=0;i<=cols;i++){const a=centerAngle+(i/cols*2-1)*half,v=surface(y,a,.3);p.push(...v.toArray());uv.push(i/cols,t*2.8);if(j<rows&&i<cols){const q=j*(cols+1)+i,b=q+cols+1;ix.push(q,b,q+1,q+1,b,b+1);}}}
 return geometry(p,ix,uv);
}
function strapGeometry(curve){
 const rows=95,sides=16,p=[],ix=[],uv=[];
 for(let j=0;j<=rows;j++){const t=j/rows,c=curve.getPoint(t),tan=curve.getTangent(t),n=new THREE.Vector3(-tan.y,tan.x,0).normalize(),b=new THREE.Vector3(0,0,1);for(let i=0;i<=sides;i++){const a=i/sides*Math.PI*2,v=c.clone().addScaledVector(n,1.3*pow(Math.cos(a),.58)).addScaledVector(b,5.5*pow(Math.sin(a),.58));p.push(...v.toArray());uv.push(i/sides,t);if(j<rows&&i<sides){const q=j*(sides+1)+i,k=q+sides+1;ix.push(q,q+1,k,q+1,k+1,k);}}}
 const g=geometry(p,ix,uv);smoothSeam(g,rows,sides);return g;
}
function glyph(text){if(typeof document==='undefined')return null;const c=document.createElement('canvas');c.width=c.height=128;const ctx=c.getContext('2d');if(!ctx)return null;ctx.font='500 78px Arial, sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle='#e8ece9';ctx.fillText(text,64,67);const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return t;}

export function createReferenceProduct(layout='lower'){
 const group=new THREE.Group();group.name='AI-key-ID06-six-view-reference';group.userData.units='mm';group.userData.coordinateConvention='+Z trigger face / -Z palm support';
 const top=new THREE.Group();top.name='reference-top-assembly';group.add(top);const palm=new THREE.Group();palm.name='reference-fixed-grip-inlays';group.add(palm);
 const grain=texture(),weave=texture(true),material=(color,o={})=>new THREE.MeshPhysicalMaterial({color,roughness:.65,metalness:.025,clearcoat:.1,clearcoatRoughness:.6,...o});
 const mats={shell:material(THEMES.light.shell),cap:material(THEMES.light.cap),pad:material(THEMES.light.pad,{roughness:.96,bumpMap:grain,bumpScale:.12,clearcoat:0}),strap:material('#62696c',{map:weave,bumpMap:weave,bumpScale:.26,roughness:.85,clearcoat:0,side:THREE.DoubleSide}),trim:material(THEMES.light.trim,{metalness:.3,roughness:.55}),accent:material(THEMES.light.accent,{metalness:.5,roughness:.38}),gap:material('#181f20',{roughness:.86}),ink:new THREE.MeshBasicMaterial({color:'#e1e9e6',toneMapped:false}),led:new THREE.MeshStandardMaterial({color:'#67d9ed',emissive:'#29b3dc',emissiveIntensity:.7})};
 const controls={},assemblies={},anchors={left:new THREE.Vector3(),right:new THREE.Vector3(),voice:new THREE.Vector3(),draw:new THREE.Vector3(),palm:new THREE.Vector3()},normals={left:TOP_NORMAL.clone(),right:TOP_NORMAL.clone(),voice:new THREE.Vector3(0,0,1),draw:new THREE.Vector3(),palm:new THREE.Vector3(0,0,-1)},pressed={left:0,right:0,voice:0,draw:0},keyMats={};
 const state={layout:LAYOUTS[layout]?layout:'reference',voiceOffset:0,drawOffset:0,explode:0,theme:'light',xray:false};
 const metadata={id:state.layout,title:'',subtitle:'',dimensions:[116,52,46],dim:'主壳约 116 × 52 × 46 mm',fixedShell:true,reference:'用户指定 ID-01 右手版六视图',points:['固定主壳外轮廓及拇指双键','背键内收，采用 SKQGAFE010 直压结构','键孔为显示网格示意，非制造 CAD'],keySizes:{left:[24,19],right:[20,17],voice:[22,15],draw:[8.5,21]},controlCenters:{},contactPoints:{},backKeyProtrusion:{voice:1.2,draw:.6},standardBackKey:BACK_KEY_STANDARD};
 function mesh(g,m,parent=group,name=''){const o=new THREE.Mesh(g,m);o.name=name;o.castShadow=true;o.receiveShadow=true;parent.add(o);return o;}
 function fixed(o){o.userData.fixedEnvelope=true;return o;}
 function tube(points,r,m,parent=group,name='',closed=false){const curve=new THREE.CatmullRomCurve3(points,closed,'centripetal');return mesh(new THREE.TubeGeometry(curve,Math.max(32,points.length*3),r,7,closed),m,parent,name);}
 const shell=fixed(mesh(shellGeometry([{y:90,w:20,h:13,r:3},{y:40,w:7.4,h:19.6,r:3}]),mats.shell,group,'reference-main-shell'));shell.userData.conceptOpenings=['voice','draw'];
 const packagingEnvelope=new THREE.Group();packagingEnvelope.name='closed-external-envelope-for-packaging';const envelopeShell=new THREE.Mesh(shellGeometry(),mats.shell),envelopeCap=new THREE.Mesh(capGeometry(),mats.cap);envelopeShell.name='reference-main-shell';envelopeCap.name='reference-sloped-top-cap';packagingEnvelope.add(envelopeShell,envelopeCap);
 fixed(mesh(capGeometry(),mats.cap,top,'reference-sloped-top-cap'));
 fixed(mesh(inlay(-Math.PI/2,8,78,2.18),mats.pad,palm,'reference-palm-inlay')); // One broad wraparound oval / teardrop grip, with no three-leaf split.
 const seam=Array.from({length:88},(_,i)=>surface(103.75,i/88*Math.PI*2,.035));fixed(tube(seam,.12,mats.trim,top,'reference-top-parting-line',true));
 const foot=Array.from({length:88},(_,i)=>surface(3.6,i/88*Math.PI*2,.025));fixed(tube(foot,.10,mats.trim,group,'reference-foot-parting-line',true));
 fixed(tube(Array.from({length:60},(_,i)=>surface(5+i/59*95,-Math.PI/2,.32)),.09,mats.trim,palm,'reference-palm-parting-line'));
 const strapCurve=new THREE.CatmullRomCurve3([new THREE.Vector3(18.7,91,-8.4),new THREE.Vector3(24.3,84,-8),new THREE.Vector3(28.7,59,-7),new THREE.Vector3(28,38,-7.6),new THREE.Vector3(20.3,13,-9.6)],false,'centripetal');
 fixed(mesh(strapGeometry(strapCurve),mats.strap,group,'reference-woven-hand-strap'));
 for(const [y,x,z]of[[91,20.1,-8.4],[13,21.4,-9.6]]){
   const angle=-.27,normal=new THREE.Vector3(Math.cos(angle),0,Math.sin(angle));
   const anchor=new THREE.Group();anchor.name=`reference-strap-anchor-${y}`;anchor.position.set(x,y,z);anchor.quaternion.setFromUnitVectors(new THREE.Vector3(0,0,1),normal);group.add(anchor);
   fixed(mesh(new THREE.CylinderGeometry(6.1,6.3,1.9,40),mats.gap,anchor,'reference-strap-anchor-base')).rotation.x=Math.PI/2;
   const rim=fixed(mesh(new THREE.TorusGeometry(4.6,.6,8,40),mats.trim,anchor,'reference-strap-anchor-ring'));rim.position.z=1.05;
   const center=fixed(mesh(new THREE.CircleGeometry(4.05,36),mats.pad,anchor,'reference-strap-anchor-disc'));center.position.z=1.2;
 }
 for(const [id,w,h,r]of[['left',24,19,6.4],['right',20,17,5.8]]){
   const a=new THREE.Group();a.name=`${id}-thumb-assembly`;top.add(a);assemblies[id]=a;
   const bezel=mesh(thumbFrame(id,w,h),mats.gap,a,`${id}-thumb-key-clearance`);bezel.rotation.x=-Math.PI/2;bezel.position.y=-1.05;
   keyMats[id]=material(THEMES.light.key,{roughness:.66});const g=thumbKeyGeometry(id,w,h);const key=mesh(g,keyMats[id],a,`${id}-thumb-key`);controls[id]=key;key.userData.pressTravel=.25;
   const t=glyph(id==='left'?'L':'R');if(t){const l=mesh(new THREE.PlaneGeometry(5.7,5.7),new THREE.MeshBasicMaterial({map:t,transparent:true,depthWrite:false,toneMapped:false,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-2}),key,`${id}-thumb-glyph`);l.rotation.set(-Math.PI/2,0,Math.PI);l.position.y=1.3;l.castShadow=false;}
   if(id==='left'){const dot=mesh(new THREE.SphereGeometry(.52,12,8),mats.ink,key,'near-key-tactile-dot');dot.scale.y=.28;dot.position.set(7,1.24,3.5);}
 }
 const voiceAssembly=new THREE.Group();voiceAssembly.name='recessed-voice-push-key-assembly';group.add(voiceAssembly);assemblies.voice=voiceAssembly;
 keyMats.voice=material(THEMES.light.key,{roughness:.58});
 const voiceBezel=mesh(skinKeyGeometry(22.9,15.9,90,.9,.35),mats.gap,voiceAssembly,'voice-key-recess-border');
 const voice=mesh(skinKeyGeometry(22,15,90,1.2,.9),keyMats.voice,voiceAssembly,'index-recessed-voice-key');controls.voice=voice;voice.userData.pressTravel=.25;
 const mic=mesh(plate(1.7,4.3,.12,.7),mats.ink,voice,'voice-microphone-capsule');mic.position.set(0,.7,.18);
 tube(Array.from({length:19},(_,i)=>{const a=Math.PI+i/18*Math.PI;return new THREE.Vector3(2.4*Math.cos(a),.25+2.4*Math.sin(a),.18);}),.15,mats.ink,voice,'voice-microphone-arc');
 const stem=mesh(plate(.28,1.4,.12,.1),mats.ink,voice,'voice-microphone-stem');stem.position.set(0,-2.7,.18);const base=mesh(plate(2.9,.28,.12,.1),mats.ink,voice,'voice-microphone-base');base.position.set(0,-3.3,.18);
 const drawAssembly=new THREE.Group();drawAssembly.name='ring-draw-key-assembly';group.add(drawAssembly);assemblies.draw=drawAssembly;
 const drawBezel=mesh(skinKeyGeometry(9.9,22.4,40,.32,.35),mats.accent,drawAssembly,'draw-golden-perimeter');
 keyMats.draw=material(THEMES.light.key,{roughness:.72});const draw=mesh(skinKeyGeometry(8.5,21,40,.6,.9),keyMats.draw,drawAssembly,'ring-finger-draw-key');controls.draw=draw;draw.userData.pressTravel=.25;
 for(const [id,c]of Object.entries(controls))c.traverse(o=>{o.userData.controlId=id;});
 const led=mesh(plate(11.6,1.05,.5,.4),mats.led,top,'reference-cyan-status-light');led.position.set(0,102.7,23.03);
 const usb=mesh(frame(10.8,4.7,8.3,2.7,.3,2),mats.trim,group,'reference-USB-C-rim');usb.rotation.x=Math.PI/2;usb.position.set(0,-.06,1);
 const hole=mesh(plate(8.2,2.6,.12,1),mats.gap,group,'reference-USB-C-aperture');hole.rotation.x=Math.PI/2;hole.position.set(0,-.07,1);
 const tongue=mesh(plate(5.7,.45,.14,.16),mats.trim,group,'reference-USB-C-tongue');tongue.rotation.x=Math.PI/2;tongue.position.set(0,-.15,1);
 const loop=mesh(frame(9.2,5.2,6.7,3,.4,2.3),mats.trim,group,'reference-lanyard-opening');loop.rotation.x=Math.PI/2;loop.position.set(0,-.06,-10);
 const loopDark=mesh(plate(6.5,2.9,.12,1.2),mats.gap,group,'reference-lanyard-aperture');loopDark.rotation.x=Math.PI/2;loopDark.position.set(0,-.07,-10);
 const internals=createInternalStack();group.add(internals.group);
 const neutralAnchors={voice:new THREE.Vector3(),draw:new THREE.Vector3()};let lastSkinKey='';
 function feedback(){for(const [id,m]of Object.entries(keyMats)){m.emissive.set(id==='draw'?'#bc8431':'#4da4a6');m.emissiveIntensity=pressed[id]*.25;}mats.led.emissive.set(pressed.draw?'#c49337':'#29b3dc');mats.led.color.set(pressed.draw?'#ebc474':'#67d9ed');}
 function updatePositions(){
   const chosen=LAYOUTS[state.layout];top.position.y=state.explode*22;palm.position.z=-state.explode*14;
   for(const id of ['left','right']){const [x,z]=chosen[id],a=assemblies[id];a.position.set(x,TOP_Y+TOP_SLOPE*z+1.5,z);a.quaternion.copy(KEY_ROTATION);controls[id].position.set(0,-pressed[id]*.25,0);normals[id].copy(TOP_NORMAL);anchors[id].set(0,1.2-pressed[id]*.25,0).applyQuaternion(a.quaternion).add(a.position);anchors[id].y+=top.position.y;}
   const vy=chosen.voiceY+state.voiceOffset,vs=frontSample(0,vy);normals.voice.copy(vs.normal);neutralAnchors.voice.copy(vs.point).add(new THREE.Vector3(0,0,1.2));
   assemblies.voice.position.copy(neutralAnchors.voice);assemblies.voice.position.z+=state.explode*28;assemblies.voice.quaternion.setFromUnitVectors(new THREE.Vector3(0,0,1),normals.voice);voice.position.set(0,0,-pressed.voice*.25);
   voiceBezel.position.set(0,0,-.3).applyQuaternion(assemblies.voice.quaternion.clone().invert());anchors.voice.copy(assemblies.voice.position).addScaledVector(normals.voice,-pressed.voice*.25);
   const dy=chosen.drawY+state.drawOffset,angle=chosen.drawFront?Math.PI/2:Math.PI*.79;
   const point=surface(dy,angle),normal=surfaceNormal(dy,angle);normals.draw.copy(normal);
   // The slim side key follows the existing surface; no plinth changes the shell.
   const a=assemblies.draw;neutralAnchors.draw.copy(point).add(chosen.drawFront?new THREE.Vector3(0,0,.6):normal.clone().multiplyScalar(.6));a.position.copy(neutralAnchors.draw);a.quaternion.setFromUnitVectors(new THREE.Vector3(0,0,1),normal);controls.draw.position.z=-pressed.draw*.25;drawBezel.position.z=-.28;
   anchors.draw.copy(a.position).addScaledVector(normal,-pressed.draw*.25);
   a.position.z+=state.explode*20;anchors.draw.z+=state.explode*20;
   const skinKey=`${vy}/${dy}`;if(skinKey!==lastSkinKey){lastSkinKey=skinKey;for(const[obj,w,h,yy,p,t]of[[voice,22,15,vy,1.2,.9],[voiceBezel,22.9,15.9,vy,.9,.35],[draw,8.5,21,dy,.6,.9],[drawBezel,9.9,22.4,dy,.32,.35]]){obj.geometry.dispose();obj.geometry=skinKeyGeometry(w,h,yy,p,t);}shell.geometry.dispose();shell.geometry=shellGeometry([{y:vy,w:20,h:13,r:3},{y:dy,w:7.4,h:19.6,r:3}]);}
   internals.setControlTargets(neutralAnchors,normals);
   internals.setTriggerPressed(pressed.voice);internals.setDrawPressed(pressed.draw);internals.setExplode(state.explode);
   anchors.palm.copy(surface(48,-Math.PI/2,.45));anchors.palm.z-=state.explode*14;
   metadata.id=state.layout;metadata.title=chosen.title;metadata.subtitle=chosen.subtitle;metadata.voiceOffset=state.voiceOffset;metadata.drawOffset=state.drawOffset;
   metadata.controlCenters=Object.fromEntries(Object.entries(assemblies).map(([id,a])=>[id,a.position.toArray()]));metadata.contactPoints=Object.fromEntries(Object.entries(anchors).filter(([id])=>id!=='palm').map(([id,v])=>[id,v.toArray()]));
   metadata.thumbCenterDistance=assemblies.left.position.distanceTo(assemblies.right.position);
   group.updateMatrixWorld(true);
 }
 function setPressed(id,amount=0){if(!(id in pressed))return;pressed[id]=clamp(amount,0,1);updatePositions();feedback();}
 function setVoiceOffset(mm=0){state.voiceOffset=clamp(mm,-6,6);updatePositions();}
 function setDrawOffset(mm=0){state.drawOffset=clamp(mm,-6,6);updatePositions();}
 function setControlLayout(name='reference'){const id=typeof name==='string'?name:name?.layout;state.layout=LAYOUTS[id]?id:'reference';updatePositions();}
 function setTheme(name='light'){const aliases={dark:'graphite',charcoal:'graphite',warm:'light',white:'light',green:'sage'};state.theme=THEMES[name]?name:aliases[name]||'light';const t=THEMES[state.theme];for(const id of ['shell','cap','pad','trim','accent'])mats[id].color.set(t[id]);for(const m of Object.values(keyMats))m.color.set(t.key);feedback();}
 function setXray(on=false){state.xray=!!on;for(const m of [mats.shell,mats.cap,mats.pad,mats.strap]){m.transparent=state.xray;m.opacity=state.xray?.10:1;m.depthWrite=!state.xray;m.needsUpdate=true;}group.traverse(o=>{if(o.isMesh&&o.userData.fixedEnvelope)o.castShadow=!state.xray;});}
 function setExplode(value=0){state.explode=clamp(value,0,1);updatePositions();}
 function dispose(){const gs=new Set(),ms=new Set(),ts=new Set();group.traverse(o=>{if(o.geometry)gs.add(o.geometry);for(const m of(Array.isArray(o.material)?o.material:[o.material]))if(m){ms.add(m);for(const k of['map','bumpMap'])if(m[k])ts.add(m[k]);}});packagingEnvelope.traverse(o=>{if(o.geometry)gs.add(o.geometry);});gs.forEach(g=>g.dispose());ms.forEach(m=>m.dispose());ts.forEach(t=>t.dispose());}
 updatePositions();feedback();return{group,controls,anchors,normals,controlNormals:normals,metadata,internals,packagingEnvelope,setPressed,setVoiceOffset,setDrawOffset,setControlLayout,setTheme,setXray,setExplode,dispose};
}
