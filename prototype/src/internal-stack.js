import * as THREE from 'three';

// Dimensioned layout study, not released mechanical CAD. All coordinates are mm.
// Positive Z is the finger / trigger face. The outer housing is not duplicated.
export const BACK_KEY_STANDARD = Object.freeze({
 type:'guided-tactile',manufacturer:'Alps Alpine',partNumber:'SKQGAFE010',
 packageSize:[5.2,5.2,1.5],nominalForceN:.98,forceToleranceN:.49,nominalStroke:.25,
 strokeTolerance:{minus:.1,plus:.2},minimumReturnForceN:.2,
 capThickness:.9,guideRodLength:3.5,switchContactSetback:4.4,pcbCenterSetback:6.3,
 pcbSize:[9,9,.8],carrierCenterSetback:7.2,
 guideBore:[2.7,2.3],rodSection:[2.4,2.0],hardStopCandidateTravel:.50,
 returnMechanism:'开关内部金属弹片自复位',
 stopStatus:'0.50 mm 仅为几何候选，需按允许过行程、公差与实测重核；不得把0.25标称触发行程直接做成死止挡。',
 source:'https://tech.alpsalpine.com/e/products/category/tact-switch/sub/02/series/skqg/',
});
// API name is retained for existing consumers; there is no rotation axis or cam.
export const TRIGGER_MECHANISM = Object.freeze({
 ...BACK_KEY_STANDARD,type:'guided-tactile',stroke:BACK_KEY_STANDARD.nominalStroke,
 pressedAngleRad:0,switchTravel:BACK_KEY_STANDARD.nominalStroke,
 restContact:[0,90,14.203],restNormal:[0,-.570681,.821172],
 note:'两背键均为短直压导向键帽，沿局部内法线压同款SMD开关；无需贯穿轴、凸轮或外加扭簧。',
});
const STATUS='CONCEPT ONLY';
const clamp=(v,a,b)=>THREE.MathUtils.clamp(Number.isFinite(Number(v))?Number(v):0,a,b);
const V=p=>new THREE.Vector3(...p);
const NOTE_ZH={
 'main-pcb':'24 × 42 × 1 mm 竖放主板预算；实际布板、连接器与元件数量尚未定版。',
 'ble-module':'保留指定 ESP32-S3-WROOM-1U-N16R8，按 18 × 19.2 × 3.2 mm 占位；模组内含 MCU。外置天线尚未完整排布。',
 'audio-power-reserve':'音频或电源器件的空间预算，不代表确定增加芯片。',
 'battery-cell':'未选型电芯，按 20 × 40 × 6 mm 预留；容量与供应商膨胀要求待确认。',
 'battery-clearance':'电芯四周按装配与膨胀预留空间；透明框不是实体电池或已验证的膨胀限值。',
 'voice-switch-pcb':'9 × 9 × 0.8 mm 独立小板，沿键面法线退入壳内；按压力经承托和固定桥传给内架。',
 'voice-tactile-switch':'采用Alps SKQGAFE010规格占位：5.2 × 5.2 × 1.5 mm、0.98 N、标称0.25 mm。由开关自身弹片复位。',
 'draw-tactile-switch':'与语音键采用同一SKQGAFE010及相同直压结构，减少定制机构。',
 'voice-plunger':'键帽底面与3.5 mm短导杆相接，导杆直接压开关，无悬空连接。演示按局部内法线走0.25 mm。',
 'draw-plunger':'与语音键相同的短导杆与矩形防倾导向，直接压开关并随键帽走0.25 mm。',
 'voice-guide-housing':'矩形导孔约2.7 × 2.3 mm，配2.4 × 2.0 mm杆截面；间隙是打印样机候选，不是已验证公差。',
 'draw-guide-housing':'与语音键相同导向；宽导架与板后承托连接，不依赖PCB弯曲导向。',
 'voice-stop-shoulder':'导架前平面构成独立止挡，候选间隙0.50 mm；需要最终开关过行程与公差数据，不能据此保证全公差保护。',
 'draw-stop-shoulder':'与语音键相同的候选止挡面；标称按压0.25 mm时还留0.25 mm几何余量。',
 'antenna-keepout':'仅为外置天线局部接馈候选：X±5、Y97..105、Z−18..−12；未排布完整47 mm FPC天线，不能据此认定天线装得下。',
 'microphone-acoustic-path':'从麦克风通向上侧开口的声路预留；避开扳机，声孔、密封件与声学性能仍需设计。',
 'usb-connector-shell':'对齐底部既有 USB-C 开口，允许接口有意穿过壳体；不套用普通元件离壳余量。',

};
const MATERIAL_ZH={frame:'塑料内架 / 支承占位',pcb:'FR-4 电路板',solder:'开关 / 封装占位',steel:'金属屏蔽壳 / 通用件',package:'集成器件封装',cell:'软包电芯占位',tape:'绝缘固定带',tray:'塑料托架',copper:'FPC 铜色路径',black:'绝缘件 / 负极线',red:'正极线',clearance:'非实体装配预留区',rf:'非实体天线净空区',audio:'非实体声路预留'};
const MODULES={
 frame:{title:'承力内架与壳体固定界面',color:'#71848b',explode:[0,0,0]},
 trigger:{title:'食指键 · 通用轻触 / 直压导向',color:'#e1b369',explode:[0,0,28]},
 drawing:{title:'绘图键 · 同款轻触 / 直压导向',color:'#d7a349',explode:[0,0,20]},
 mainboard:{title:'竖向主板与器件占位',color:'#319c8e',explode:[0,0,-22]},
 battery:{title:'低位电芯与独立托架',color:'#a4b5c0',explode:[0,0,24]},
 usb:{title:'底部 USB-C 子板与接口',color:'#778b9f',explode:[0,-18,0]},
 topControls:{title:'顶控双小板 / 开关 / 顶杆',color:'#4e9f92',explode:[0,25,0]},
 audioRf:{title:'麦克风声路与天线净空候选',color:'#6fb8cf',explode:[-24,0,0]},
 harness:{title:'FPC 与电池线连接路径',color:'#de9a4a',explode:[0,0,0]},
};

export function createInternalStack(){
 const group=new THREE.Group();group.name='ID06-internal-stack';group.userData.units='mm';
 const modules={},parts=[],backAssemblies={},movingBackParts={},backBridges=[],drawFollowers=[],state={explode:0,voiceOffset:0,drawOffset:0,triggerPressed:0,drawPressed:0};
 const poses={voice:{anchor:new THREE.Vector3(0,90,14.203),normal:new THREE.Vector3(0,-.570681,.821172).normalize()},draw:{anchor:new THREE.Vector3(0,40,14.665),normal:new THREE.Vector3(0,.02189,.99976).normalize()}};
 const mats={
 frame:new THREE.MeshStandardMaterial({color:'#64777e',roughness:.73,metalness:.07,transparent:true,opacity:.75}),
 pcb:new THREE.MeshStandardMaterial({color:'#287d70',roughness:.69,metalness:.04}),
 solder:new THREE.MeshStandardMaterial({color:'#b8c3c8',roughness:.4,metalness:.7}),
 steel:new THREE.MeshStandardMaterial({color:'#c6d0d7',roughness:.3,metalness:.85}),
 switchEnvelope:new THREE.MeshBasicMaterial({color:'#aebfc4',transparent:true,opacity:.12,depthWrite:false}),
 package:new THREE.MeshStandardMaterial({color:'#273238',roughness:.8}),
 cell:new THREE.MeshStandardMaterial({color:'#afbec9',roughness:.4,metalness:.35,transparent:true,opacity:.82}),
 tape:new THREE.MeshStandardMaterial({color:'#d69c41',roughness:.68,transparent:true,opacity:.72}),
 tray:new THREE.MeshStandardMaterial({color:'#627789',roughness:.76,transparent:true,opacity:.68}),
 copper:new THREE.MeshStandardMaterial({color:'#d49048',roughness:.46,metalness:.45}),
 black:new THREE.MeshStandardMaterial({color:'#212c31',roughness:.84}),
 red:new THREE.MeshStandardMaterial({color:'#bf6156',roughness:.72}),
 clearance:new THREE.MeshBasicMaterial({color:'#eeae59',transparent:true,opacity:.085,depthWrite:false,side:THREE.DoubleSide}),
 rf:new THREE.MeshBasicMaterial({color:'#6ed4ef',transparent:true,opacity:.10,depthWrite:false,side:THREE.DoubleSide}),
 audio:new THREE.MeshStandardMaterial({color:'#80c6d6',roughness:.46,transparent:true,opacity:.55}),
 };
 for(const[id,info]of Object.entries(MODULES)){
   const m=new THREE.Group();m.name=`internal-module-${id}`;m.userData={id,moduleId:id,title:info.title,status:STATUS,explodeVector:info.explode};modules[id]=m;group.add(m);
 }
 function add(geometry,material,moduleId,id,title,dimension,note,options={}){
   const parent=options.parent||modules[moduleId],mesh=new THREE.Mesh(geometry,mats[material]||material);
   mesh.name=id;mesh.castShadow=true;mesh.receiveShadow=true;parent.add(mesh);
   const technical=note,category=options.category||'support';
   const readable=NOTE_ZH[id]||(id.includes('stop-shoulder')?BACK_KEY_STANDARD.stopStatus:id.startsWith('mainboard-standoff')?'主板后方塑料隔离柱；Y95 上部采用塑料热铆定位，不在天线净空内放金属螺钉。':id.includes('back-key')?'背键固定桥把按压力传给内架，PCB保持刚性承托。':category==='wire'?'连接路径示意；FPC 宽度、弯曲半径、固定和应力释放待工程布线。':category==='envelope'?'半透明空间预算，用于检查装配余量；不是额外的实体零件。':options.criticalElectronic?'电子件尺寸与放置占位，尚未确定最终料号；检查离壳余量和相邻件空间。':'实体支承占位；连接和承力方向已示意，材料、公差与刚度仍需样机验证。');
   const data={id,partId:id,moduleId,title,material:options.materialName||MATERIAL_ZH[material]||material,status:STATUS,dimension,dimensions:dimension,note:readable,technical,
     category:options.category||'support',criticalElectronic:!!options.criticalElectronic,
     ...(options.allowedOverlapWith?{allowedOverlapWith:options.allowedOverlapWith}:{}),
     ...(options.intentionalPortPenetration?{intentionalPortPenetration:true}:{}),
   };
   mesh.userData=data;const record={...data,mesh,object:mesh};parts.push(record);return mesh;
 }
 function box(moduleId,id,title,size,position,material,note,options={}){
   const mesh=add(new THREE.BoxGeometry(...size),material,moduleId,id,title,size,note,options);mesh.position.copy(V(position));return mesh;
 }
 function cylinder(moduleId,id,title,radius,length,position,direction,material,note,options={}){
   const g=new THREE.CylinderGeometry(radius,radius,length,24),mesh=add(g,material,moduleId,id,title,[radius*2,length,radius*2],note,options);
   mesh.position.copy(V(position));mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),V(direction).normalize());return mesh;
 }
 function beam(moduleId,id,title,a,b,radius,material,note,options={}){
   const pa=V(a),pb=V(b),d=pb.clone().sub(pa);return cylinder(moduleId,id,title,radius,d.length(),pa.clone().add(pb).multiplyScalar(.5).toArray(),d.toArray(),material,note,options);
 }
 function wire(moduleId,id,title,points,radius,material,note,options={}){
   const curve=new THREE.CatmullRomCurve3(points.map(V),false,'centripetal');return add(new THREE.TubeGeometry(curve,Math.max(24,points.length*9),radius,8,false),material,moduleId,id,title,[radius*2,'路径',radius*2],note,{category:'wire',...options});
 }
 function envelope(moduleId,id,title,size,position,material,note){
   const mesh=box(moduleId,id,title,size,position,material,note,{category:'envelope'});
   const outline=new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry),new THREE.LineBasicMaterial({color:material==='rf'?'#73c7dc':'#d79a48',transparent:true,opacity:.76}));outline.name=`${id}-outline`;mesh.add(outline);return mesh;
 }
 function annulus(moduleId,id,title,outer,inner,length,position,direction,material,note){
   const shape=new THREE.Shape();shape.absarc(0,0,outer,0,Math.PI*2,false);const hole=new THREE.Path();hole.absarc(0,0,inner,0,Math.PI*2,true);shape.holes.push(hole);
   const g=new THREE.ExtrudeGeometry(shape,{depth:length,bevelEnabled:false,curveSegments:28});g.translate(0,0,-length/2);
   const mesh=add(g,material,moduleId,id,title,[outer*2,outer*2,length],note);mesh.position.copy(V(position));mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0,0,1),V(direction));return mesh;
 }

 // An open ladder frame leaves board and cell visible in the cutaway. Four
 // positive interfaces reach the future housing ribs; no PCB carries grip load.
 for(const s of[-1,1]){
   box('frame',`frame-rail-${s}`,`${s<0?'左':'右'}承力立柱`,[1.8,88,2],[s*10.9,52,-11.5],'frame','PA12 / GF-PC candidate rail; section and fastening require stiffness validation.');
   for(const[y,x,z]of[[18,16.5,-8],[82,12.8,-8]]){
     beam('frame',`frame-fixing-arm-${s}-${y}`,'通向壳体筋柱的固定臂',[s*10.9,y,-11.5],[s*x,y,z],1.25,'frame','Explicit frame-to-housing interface; the matching shell boss is not part of this module.');
     annulus('frame',`frame-housing-boss-${s}-${y}`,'壳体固定孔界面',2.4,1.1,3,[s*x,y,z],[1,0,0],'frame','2.2 mm candidate fixing bore; intended to mate to a shell rib, not a fastener selection.');
   }
   beam('frame',`frame-upper-neck-outboard-${s}`,'上颈桥先向主板外侧绕行',[s*10.9,88,-11.5],[s*13.5,88,-10.5],1,'frame','First move outboard behind the PCB, before crossing toward the key carrier.');beam('frame',`frame-upper-neck-arm-${s}`,'上颈固定承力桥',[s*13.5,88,-10.5],[s*13.6,93.9,3.5],1,'frame','The forward bridge stays outside X±12.5, clear of the 24 mm PCB and ESP32 module.');box('frame',`frame-neck-junction-${s}`,'上颈固定接合座',[3.2,3.2,3.2],[s*13.6,93.9,3.5],'frame','Solid junction for the top-control support and guided back-key carrier.');
 }
 for(const y of[8.5,54,94])box('frame',`frame-cross-member-${y}`,'内架横梁',[23.6,2,2],[0,y,-11.5],'frame','Connects both rails; open spaces reserve electronics and battery volume.');
 for(const y of[58,95])for(const x of[-7.2,7.2]){
   beam('frame',`mainboard-mount-arm-${x}-${y}`,'主板支承耳',[Math.sign(x)*10.9,y,-11.5],[x,y,-10.7],.8,'frame','Side tab separates mounting load from populated board areas.');
   cylinder('frame',`mainboard-standoff-${x}-${y}`,'主板后方隔离柱',1.25,3.2,[x,y,-9.1],[0,0,1],'frame','3.2 mm spacing to the PCB back face. Upper Y95 standoffs use plastic heat-stakes, with no metal screw placed in the RF reservation.');
 }

 // Mainboard PCB and separately sized packages. Coplanar package mounting
 // contact is intentional; no arbitrary overlapping bounding blocks are used.
 box('mainboard','main-pcb','ESP32-S3 竖向主板占位',[24,42,1],[0,77,-7],'pcb','24 × 42 × 1 mm layout budget. Board design, connector placement and component count remain open.',{category:'pcb',criticalElectronic:true,materialName:'FR-4 1.0 mm'});
 box('mainboard','ble-module','ESP32-S3-WROOM-1U 尺寸占位',[18,19.2,3.2],[0,86,-4.9],'solder','ESP32-S3-WROOM-1U-N16R8 requirement: 18 × 19.2 × 3.2 mm module envelope. An external antenna still requires a complete installation route.',{category:'component',criticalElectronic:true,materialName:'ESP32-S3-WROOM-1U-N16R8 模组占位'});
 box('mainboard','audio-power-reserve','音频 / 电源器件预留',[6.5,6.5,1.2],[0,68,-5.9],'package','Audio / power package reserve only; the ESP32-S3 module contains the MCU, so this is not a second processor.',{category:'component',criticalElectronic:true});
 box('mainboard','imu-package','IMU 封装占位',[2.5,3,.83],[5.5,73.5,-6.085],'package','2.5 × 3 × 0.83 mm IMU class; route and vibration isolation are unverified.',{category:'component',criticalElectronic:true});
 box('mainboard','power-package','充电与电源封装占位',[3.6,4.2,1],[4.4,59.5,-6],'package','Power management is allocated at the main PCB lower end, away from the antenna.',{category:'component',criticalElectronic:true});
 box('mainboard','flash-package','存储 / 辅助封装占位',[4.2,4.2,1],[-4.3,59.5,-6],'package','Optional auxiliary package footprint; presence is not a finalized BOM.',{category:'component',criticalElectronic:true});
 envelope('mainboard','mainboard-population-envelope','主板器件预留区',[26,44,8],[0,77,-5],'clearance','Reserved populated-board volume; transparent planning space, not another physical object.');

 // Low cell is carried by its own open tray, away from the pointer sensor PCB.
 box('battery','battery-cell','电芯实体尺寸占位',[20,40,6],[0,31,-2],'cell','Unselected 20 × 40 × 6 mm cell envelope; capacity and swelling specification remain unconfirmed.',{category:'cell',criticalElectronic:true,materialName:'Pouch cell placeholder'});
 envelope('battery','battery-clearance','电芯装配 / 膨胀余量框',[22,44,8],[0,31,-2],'clearance','1 mm lateral/depth plus 2 mm end planning allowance; replace with the selected supplier swelling requirement.');
 box('battery','battery-tray-back','电池托架背板',[22.8,43,1],[0,31,-7],'tray','Independent load-bearing tray behind the reserved cell envelope.');
 for(const x of[-11.8,11.8])box('battery',`battery-tray-rail-${x}`,'电池托架侧轨',[1,42,8],[x,31,-2],'tray','Retains the cell through padding; side rails stay outside the cell allowance.');
 for(const y of[8.2,53.8])box('battery',`battery-tray-end-${y}`,'电池托架端部限位',[24.6,1,8],[0,y,-2],'tray','End limit is outside the planned allowance.');
 box('battery','battery-retaining-tape','电池柔性固定带',[20.8,5,.2],[0,31,2.65],'tape','Illustrative removable insulating restraint, not compressive preload.');
 for(const y of[15,48])for(const x of[-8,8])beam('battery',`battery-mount-${x}-${y}`,'电池托架与内架连接',[x,y,-7.5],[x,y,-10.5],.8,'tray','Separates the cell tray from the rear structural frame.');

 // Both back controls use one small off-the-shelf tactile-switch package.
 // All local +Z axes point outward. P is the neutral exterior finger contact.
 function rectangularGuideGeometry(){
   const shape=new THREE.Shape();shape.moveTo(-5.3,-4);shape.lineTo(5.3,-4);shape.lineTo(5.3,4);shape.lineTo(-5.3,4);shape.closePath();
   const hole=new THREE.Path();hole.moveTo(-1.35,-1.15);hole.lineTo(-1.35,1.15);hole.lineTo(1.35,1.15);hole.lineTo(1.35,-1.15);hole.closePath();shape.holes.push(hole);
   const g=new THREE.ExtrudeGeometry(shape,{depth:2.2,bevelEnabled:false,steps:1});g.translate(0,0,-1.1);return g;
 }
 for(const id of ['voice','draw']){
   const moduleId=id==='voice'?'trigger':'drawing',assembly=new THREE.Group();assembly.name=`${id}-guided-back-key`;modules[moduleId].add(assembly);backAssemblies[id]=assembly;
   box(moduleId,`${id}-switch-pcb`,`${id==='voice'?'语音':'绘图'}开关小板`,BACK_KEY_STANDARD.pcbSize,[0,0,-6.3],'pcb','PCB plane is derived from the neutral exterior contact and local surface normal.',{parent:assembly,category:'pcb',criticalElectronic:true,materialName:'FR-4 0.8 mm'});
   const sw=box(moduleId,`${id}-tactile-switch`,'SKQGAFE010 通用轻触开关包络',BACK_KEY_STANDARD.packageSize,[0,0,-5.15],'switchEnvelope','Alps SKQGAFE010, nominal 0.98 N / 0.25 mm; whole package envelope includes its actuator.',{parent:assembly,category:'component',criticalElectronic:true,materialName:'Alps SKQGAFE010 5.2×5.2×1.5'});
   box(moduleId,`${id}-switch-metal-case`,'轻触开关金属罩示意',[5.2,5.2,1.1],[0,0,-5.35],'solder','Visual metal cover inside the declared 1.5 mm package envelope.',{parent:assembly});
   const actuator=box(moduleId,`${id}-switch-actuator`,'开关自复位压头示意',[1.8,1.8,.4],[0,0,-4.6],'black','Top actuator returns by the switch internal metal dome; no custom coil spring is added.',{parent:assembly});
   const rod=box(moduleId,`${id}-plunger`,'短直压导杆',[2.4,2.0,3.5],[0,0,-2.65],'frame','Rigid link touches the cap underside at P-0.9N and the switch actuator at P-4.4N.',{parent:assembly});
   const flange=box(moduleId,`${id}-moving-flange`,'键帽下侧防脱 / 限位肩',[6.8,6.4,.5],[0,0,-1.2],'frame','Moves with the cap and rod. Its rear surface approaches the independent guide-housing stop plane.',{parent:assembly});
   const guide=add(rectangularGuideGeometry(),'frame',moduleId,`${id}-guide-housing`,'矩形防倾导向架',[10.6,8,2.2],'The actual through-hole admits the 2.4 × 2.0 mm rod with a nominal 0.15 mm clearance per side.',{parent:assembly});guide.position.z=-3.05;
   // A visible thin rim identifies the stop plane; its support is the guide frame.
   for(const side of[-1,1])box(moduleId,`${id}-stop-shoulder-${side}`,'独立止挡承力面',[2.0,5.8,.08],[side*2.4,0,-1.99],'tray','Stop face at P-1.95N leaves 0.50 mm travel from the neutral moving-flange back. This limit is provisional.',{parent:assembly});
   box(moduleId,`${id}-switch-carrier`,'小板后方刚性承托',[11,11,1],[0,0,-7.2],'frame','Carrier touches the board back at P-6.7N and connects to the device frame.',{parent:assembly});
   for(const side of[-1,1])box(moduleId,`${id}-guide-carrier-leg-${side}`,'导向架直连承托的侧筋',[.8,3,3.6],[side*4.9,0,-5.75],'frame','Side legs bypass the PCB edge and join guide and carrier; they do not rely on PCB flex.',{parent:assembly});
   movingBackParts[id]={rod,flange,actuator};
   for(const side of[-1,1]){
     const fixedEnd=id==='voice'?[side*13.6,93.9,3.5]:[side*13.4,40,4.5];
     const arm=beam(moduleId,`${id}-back-key-frame-bridge-${side}`,'背键承托接入内架',[side*5.5,0,0],fixedEnd,.75,'frame','Adaptive support connects the carrier to a fixed side-frame junction.');
     backBridges.push({mesh:arm,id,side,length:arm.geometry.parameters.height,fixedEnd:V(fixedEnd)});
   }
 }
 for(const side of[-1,1]){
   const rail=beam('drawing',`draw-side-return-${side}`,'绘图支架绕开电池侧轨',[side*13.4,40,4.5],[side*13.4,40,-10.2],.65,'frame','Return arm remains outside the unchanged battery tray.');
   const foot=beam('drawing',`draw-frame-joint-${side}`,'绘图固定桥接内架',[side*13.4,40,-10.2],[side*10.9,40,-11.5],.65,'frame','Mechanical load returns to the vertical frame rails.');
   drawFollowers.push({mesh:rail,y:rail.position.y},{mesh:foot,y:foot.position.y});
 }

 // Bottom USB board lies flat so the connector opens through the existing -Y port.
 box('usb','usb-pcb','底部 USB-C 子板',[14,.8,8.2],[0,5.1,1],'pcb','14 × 8.2 mm horizontal daughterboard; the connector is aligned to the outer bottom port.',{category:'pcb',criticalElectronic:true,materialName:'FR-4 0.8 mm'});
 const usbBody=box('usb','usb-connector-shell','USB-C 母座外壳占位',[9.2,5.8,3.2],[0,2.1,1],'steel','Intentional passage through the bottom aperture; not required to clear the housing wall.',{category:'connector',intentionalPortPenetration:true,materialName:'Shielded USB-C receptacle placeholder'});
 box('usb','usb-connector-tongue','USB-C 接口舌片',[6,.18,.7],[0,-.84,1],'black','Visible mating tongue is illustrative; no certified connector footprint is implied.',{category:'connector',intentionalPortPenetration:true});
 for(const s of[-1,1])beam('usb',`usb-board-support-${s}`,'USB 子板与底框支承',[s*5.8,6.2,-2.5],[s*8,8.5,-10.5],.85,'frame','Mechanical connector load returns into the lower frame.');

 // Two small top islands fit the asymmetric deck more honestly than a wide
 // rectangular board crossing its rear corner. Both contacts retain the C keys.
 const topNormal=new THREE.Vector3(0,1,.2).normalize(),topRotation=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1,0,0),Math.atan(.2));
 for(const[id,x,z,w,d]of[['left',-8.5,8,15,11],['right',8.5,-10,13,10]]){
   const point=new THREE.Vector3(x,107-.2*z,z).addScaledVector(topNormal,-2.2),pcb=box('topControls',`top-${id}-pcb`,`${id==='left'?'近端 L':'远端 R'} 顶控小板`,[w,.8,d],point.toArray(),'pcb','Separate board island follows the sloped deck; joined to the mainboard by flex.',{category:'pcb',criticalElectronic:true,materialName:'FR-4 0.8 mm'});pcb.quaternion.copy(topRotation);
   const sw=box('topControls',`top-${id}-switch`,'拇指键轻触开关',[4.2,1.8,3.2],point.clone().addScaledVector(topNormal,1.3).toArray(),'solder','Candidate top tactile switch, normal to the deck.',{category:'component',criticalElectronic:true});sw.quaternion.copy(topRotation);
   cylinder('topControls',`top-${id}-plunger`,'拇指键绝缘顶杆',.85,3.35,point.clone().addScaledVector(topNormal,3.88).toArray(),topNormal.toArray(),'frame','Short guided plunger closes the gap between the PCB switch and exterior key underside.');
   for(const side of[-1,1])cylinder('topControls',`top-${id}-mount-${side}`,'顶控小板定位柱',1,2.5,point.clone().add(new THREE.Vector3(side*(w/2-1.8),-1.5,0)).toArray(),topNormal.toArray(),'frame','Locating post reaches the upper internal frame; fixing detail is not finalized.');
 }

 // The top-board posts terminate on real saddles and two side/rear bridges.
 // The left bridge follows the fixed upper-neck junction outside the PCB edge.
 beam('frame','top-left-post-saddle','L 小板两定位柱的实体承托桥',[-14.2,100.5169,7.3233],[-2.8,100.5169,7.3233],.8,'frame','Saddle directly meets the two lower post ends; it is above the moving trigger arm.');
 beam('frame','top-left-outer-bridge','L 顶控桥接上颈固定座',[-14.2,100.5169,7.3233],[-17.3,99.8,7.8],.75,'frame','Existing outer bridge remains fixed and now meets the fixed upper-neck junction.');
 beam('frame','top-left-vertical-web','L 顶控桥下接上颈内架',[-17.3,99.8,7.8],[-17.3,93,2.8],.75,'frame','Side web creates a continuous load path rather than suspended PCB posts.');
 beam('frame','top-left-frame-foot','L 顶控桥与上颈固定座连接',[-17.3,93,2.8],[-13.6,93.9,3.5],.75,'frame','Foot meets the fixed upper-neck frame junction; no axle support remains.');
 beam('frame','top-right-post-saddle','R 小板两定位柱的实体承托桥',[3.8,104.1169,-10.6767],[13.2,104.1169,-10.6767],.8,'frame','Rear saddle meets both post ends above the antenna reservation.');
 beam('frame','top-right-rear-web','R 顶控后侧支撑筋',[13.2,104.1169,-10.6767],[13.4,97,-11.5],.75,'frame','Rear-side support stays outside the antenna X+8 boundary.');
 beam('frame','top-right-frame-foot','R 顶控后桥接入内架',[13.4,97,-11.5],[10.9,94,-11.5],.75,'frame','Connects to the top of the vertical frame rail.');

 // Audio path and RF reservations are explicit translucent spaces, not claimed
 // acoustic / antenna performance. The microphone avoids the moving trigger.
 box('audioRf','microphone-pcb','麦克风小板',[7,.8,7],[-10,104.8,-2],'pcb','Horizontal microphone PCB above the trigger swept volume, between the asymmetric top-control islands.',{category:'pcb',criticalElectronic:true});
 box('audioRf','microphone-package','MEMS 麦克风封装占位',[4,1.2,3],[-10,105.8,-2],'package','4 × 3 × 1.2 mm package class; bottom/top-port type remains unselected.',{category:'component',criticalElectronic:true});
 wire('audioRf','microphone-acoustic-path','麦克风声路候选',[[-10,106.45,-2],[-13,106.8,3],[-17,105.4,9],[-18,103.5,13]],1.15,'audio','Reserved gasket / acoustic tube toward an unobstructed upper-side opening; port and sealing must be designed.',{category:'acoustic'});
 envelope('audioRf','antenna-keepout','外置天线局部接馈净空候选',[10,8,6],[0,101,-15],'rf','Local external-antenna feed reservation only: X±5, Y97..105, Z-18..-12. This DOES NOT represent the complete 47 mm FPC antenna or prove that it fits.');parts.at(-1).category='keepout';parts.at(-1).mesh.userData.category='keepout';

 // Distinct paths make the electrical topology inspectable; connector bends,
 // strain relief and bend radius will need routing in engineering CAD.
 wire('harness','battery-positive-lead','电芯正极连接路径',[[3,52,0],[6,54,-2],[6,56,-4],[4.4,58,-5.8]],.34,'red','Illustrative low-voltage battery lead; termination not yet selected.');
 wire('harness','battery-negative-lead','电芯负极连接路径',[[-3,52,0],[-6,54,-2],[-6,56,-4],[-4.3,58,-5.8]],.34,'black','Paired battery return, separated from the RF upper end.');
 wire('harness','usb-main-flex','USB 子板至主板 FPC',[[-5,5.5,1],[-12.3,9,2.8],[-12.5,35,3.3],[-11.9,54,-2],[-7,57,-6.4]],.44,'copper','Flex routing centreline only; width, bend radii and EMC treatment remain to be engineered.');
 wire('harness','draw-main-flex','绘图小板连接路径',[[4.3,43.5,8.3],[10.5,48,8],[12,53,2],[8,59,-6.3]],.38,'copper','Routes around the cell side, outside its reserved centre volume.');
 wire('harness','voice-main-flex','语音开关小板连接路径',[[-3.5,93.5,9],[-11,91,5],[-13.4,86,0],[-10,82,-6.3]],.34,'copper','Flexible interconnect follows the fixed support bridge, clear of the short guided rod.');
 wire('harness','top-main-flex','顶控双板连接路径',[[-8.5,104.7,8],[-6,105,0],[8.5,108.6,-10],[10.5,101,-11],[9.6,94,-9]],.38,'copper','Top control islands connect around the RF reservation, not through its middle.');
 wire('harness','microphone-main-flex','麦克风小板连接路径',[[-12.5,104.5,-2],[-14.5,102,-3],[-13.5,98,-5],[-10,94,-6.3]],.28,'copper','Route is provisional and does not establish acoustic or RF performance.');

 const metadata={status:STATUS,units:'mm',title:'C 版通用轻触直压结构占位',assumedWallThickness:1.5,electronicInnerClearanceTarget:1,
   clearanceBasis:'Critical electronics are checked at least 2.5 mm from the outer surface: 1.5 mm assumed wall + 1 mm planning clearance. Port penetration, supports and non-solid reservation volumes are classified separately.',
   mechanism:TRIGGER_MECHANISM,backKeyStandard:BACK_KEY_STANDARD,modules:MODULES,source:'Geometric fit to the selected reference-product outer envelope; package dimensions are illustrative budgets, not released selections.',
 };
 function update(){
   for(const[id,module]of Object.entries(modules))module.position.copy(V(MODULES[id].explode)).multiplyScalar(state.explode);
   for(const id of['voice','draw']){
     const pose=poses[id],assembly=backAssemblies[id],offset=id==='voice'?state.voiceOffset:state.drawOffset;
     assembly.position.copy(pose.anchor);assembly.position.y+=offset;
     assembly.quaternion.setFromUnitVectors(new THREE.Vector3(0,0,1),pose.normal);
     const amount=id==='voice'?state.triggerPressed:state.drawPressed,travel=amount*BACK_KEY_STANDARD.nominalStroke,m=movingBackParts[id];
     m.rod.position.z=-2.65-travel;m.flange.position.z=-1.2-travel;m.actuator.position.z=-4.6-travel;
   }
   for(const arm of backBridges){
     const a=new THREE.Vector3(arm.side*5.5,0,-7.2).applyQuaternion(backAssemblies[arm.id].quaternion).add(backAssemblies[arm.id].position),b=arm.fixedEnd.clone();
     if(arm.id==='draw')b.y=backAssemblies.draw.position.y;
     const direction=b.clone().sub(a);arm.mesh.position.copy(a).add(b).multiplyScalar(.5);arm.mesh.scale.y=direction.length()/arm.length;arm.mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),direction.normalize());
   }
   for(const follower of drawFollowers)follower.mesh.position.y=follower.y+backAssemblies.draw.position.y-40;
   group.updateMatrixWorld(true);
 }
 function setExplode(amount=0){state.explode=clamp(amount,0,1);update();}
 function setModuleVisible(id,on=true){if(modules[id])modules[id].visible=!!on;}
 function setTriggerPressed(value=false){state.triggerPressed=typeof value==='boolean'?(value?1:0):clamp(value,0,1);update();}
 function setDrawPressed(value=false){state.drawPressed=typeof value==='boolean'?(value?1:0):clamp(value,0,1);update();}
 function setControlOffsets(voiceOffset=0,drawOffset=0){state.voiceOffset=clamp(voiceOffset,-6,6);state.drawOffset=clamp(drawOffset,-6,6);update();}
 function setVoiceOffset(value=0){setControlOffsets(value,state.drawOffset);}
 function setDrawOffset(value=0){setControlOffsets(state.voiceOffset,value);}
 function vector(value){return value?.isVector3?value.clone():Array.isArray(value)?V(value):null;}
 function setBackKeyPose(id,pose={}){
   if(!poses[id])return;const anchor=vector(pose.anchor||pose.contact),normal=vector(pose.normal);
   if(anchor&&anchor.toArray().every(Number.isFinite))poses[id].anchor.copy(anchor);
   if(normal&&normal.lengthSq()>1e-8&&normal.toArray().every(Number.isFinite))poses[id].normal.copy(normal).normalize();
   if(id==='voice')state.voiceOffset=0;else state.drawOffset=0;update();
 }
 function setControlTargets(anchors={},normals={}){for(const id of['voice','draw'])setBackKeyPose(id,{anchor:anchors[id],normal:normals[id]});}
 function reset(){state.explode=state.voiceOffset=state.drawOffset=state.triggerPressed=state.drawPressed=0;Object.values(modules).forEach(m=>{m.visible=true;});update();}
 function dispose(){const gs=new Set(),ms=new Set();group.traverse(o=>{if(o.geometry)gs.add(o.geometry);for(const m of(Array.isArray(o.material)?o.material:[o.material]))if(m)ms.add(m);});gs.forEach(g=>g.dispose());ms.forEach(m=>m.dispose());}
 update();
 for(const part of parts){const b=new THREE.Box3().setFromObject(part.mesh);part.restBBox={min:b.min.toArray(),max:b.max.toArray()};part.mesh.userData.restBBox=part.restBBox;}
 for(const[id,module]of Object.entries(modules)){const b=new THREE.Box3().setFromObject(module);module.userData.restBBox={min:b.min.toArray(),max:b.max.toArray()};}
 const bbox=new THREE.Box3().setFromObject(group);metadata.restBBox={min:bbox.min.toArray(),max:bbox.max.toArray()};
 return{group,modules,parts,metadata,mechanism:TRIGGER_MECHANISM,setExplode,setModuleVisible,setTriggerPressed,setDrawPressed,setControlOffsets,setVoiceOffset,setDrawOffset,setControlTargets,setBackKeyPose,reset,resetState:reset,dispose};
}
