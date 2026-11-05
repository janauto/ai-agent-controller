if(identity.uuid!=='3b8c2b816491732f')throw Error('Wrong isolated main PCB');
const baseline={"records_sha256": "132bae3cbe64df2c7691abd74fb41f6c995c293bf025f6d9119cf3821cc77bab", "components_sha256": "87718a77453035d8367c9fca5d9ce64c81973e9a67404e749848e82ffcfbb320", "components": 64, "restore": "38-main-USB-matched-before-electrical-fixes-WIP.epro2", "native_r6_snapshot": "main-r6-initial-readback.json"};
const before=await eda.sys_FileManager.getDocumentSource();const records=before.split('\n').filter(l=>l.includes('||')).map(l=>{const[h,b]=l.split('||');return{h:JSON.parse(h),b:JSON.parse(b.replace(/\|$/,''))};});
// This guard changes transport size, not the set of protected geometry fields.
// Missing Web Crypto is a hard failure before any native write.
if(typeof crypto==='undefined'||!crypto.subtle)throw Error('SHA-256 unavailable; no mutation permitted');
const sha256Rows=async rows=>{
 rows.sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0);
 const bytes=new TextEncoder().encode(JSON.stringify(rows));
 return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
};
const routeTuples=records.filter(r=>r.h.type==='LINE'||r.h.type==='VIA').map(({h,b})=>h.type==='LINE'?[h.id,'LINE',b.netName,b.layerId,b.startX,b.startY,b.endX,b.endY,b.width,b.locked]:[h.id,'VIA',b.netName,b.centerX,b.centerY,b.holeDiameter,b.viaDiameter,b.topSolderExpansion,b.bottomSolderExpansion,b.locked]);
if(await sha256Rows(routeTuples)!==baseline.records_sha256)throw Error('Original route geometry changed; no mutation permitted');
const components=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveComponent.getAll()));
const pose=c=>[c.primitiveId,c.designator,c.x,c.y,c.layer,((c.rotation%360)+360)%360,c.footprint.uuid,c.pads.map(p=>[String(p.padNumber),p.net]).sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0)];
if(components.length!==baseline.components||await sha256Rows(components.map(pose))!==baseline.components_sha256)throw Error('Component geometry or pad net changed; no mutation permitted');

const addition={"props": {"Unique ID": "packv03_r5_r20", "Add into BOM": "yes", "Convert to PCB": "yes", "Device": "036ddf8820da6804", "Footprint": "cbc2853ae7812d3d", "PCB Layer": "Default", "Symbol": "0d40a0f0edaaac0b", "Designator": "R20", "3D Model": "fc143cca1e79419f9cd78b61e9279f08|97be4eb72ce146b1b2c83b2b56b91851", "3D Model Title": "R0603", "3D Model Transform": "31.8897,63.7794,0,90,0,0,0,0,0", "Name": "2.21k", "Manufacturer": "YAGEO(国巨)", "Supplier": "LCSC", "Manufacturer Part": "RT0603BRD072K21L", "Supplier Part": "C705758", "LCSC Part Name": "薄膜电阻 2.21kΩ ±0.1% 100mW", "Supplier Footprint": "0603", "JLCPCB Part Class": "Extended Part", "Datasheet": "https://item.szlcsc.com/datasheet/RT0603BRD072K21L/742278.html", "Type": "薄膜电阻", "Value": "2.21k", "Tolerance": "±0.1%", "Power(Watts)": "100mW", "Voltage-Supply(Max)": "75V", "Temperature Coefficient": "±25ppm/℃", "Operating Temperature": "-55℃~+155℃", "Description": "电阻类型:薄膜电阻;阻值:2.21kΩ;精度:±0.1%;功率:100mW;工作电压:75V;温度系数:±25ppm/℃;", "Reuse Block": "", "Group ID": "", "Channel ID": "$1I871", "Function": "MAX98357A SD_MODE series current limiting; GPIO16 low=shutdown", "DeviceName": "PACK_V03_R5_TYPED_C705758", "FootprintName": "R0603"}, "altLibs": {"devices": [], "footprints": []}, "pinInfoMap": {"1": {"name": "1", "number": "1", "net": "AMP_EN", "pinClass": "", "pinDifferentialPairClass": "", "props": {"Pin Number": "1"}}, "2": {"name": "2", "number": "2", "net": "AMP_SD", "pinClass": "", "pinDifferentialPairClass": "", "props": {"Pin Number": "2"}}}};
const timing={"Reset Timeout": "CT open: 20ms typical (12ms min, 28ms max)", "Function": "VBUS presence supervisor; SENSE falling asserts RESET, rising releases RESET after CT-open delay", "Description": "TPS3808G01 adjustable supervisor, open-drain RESET; CT open gives 20ms typical reset release delay (12-28ms). See TI SBVS050N timing table.", "Sense Propagation Delay": "SENSE falling to RESET low: 20us typical; not the reset release delay", "Timing Source": "https://www.ti.com/lit/ds/symlink/tps3808.pdf; SBVS050N timing characteristics"};
const remove=["a5c4ad3ce23162f2", "e39cae434879f8cc", "7cbd8f5c89587571"];
const plan={"lines": [{"net": "AMP_SD", "layer": 1, "width": 0.16, "a": [11.24997242, 68.92500058], "b": [10.8, 69.375]}, {"net": "AMP_SD", "layer": 1, "width": 0.16, "a": [10.8, 69.375], "b": [9.2, 69.375]}, {"net": "AMP_SD", "layer": 1, "width": 0.16, "a": [9.2, 69.375], "b": [8.8, 69.775]}, {"net": "AMP_SD", "layer": 1, "width": 0.16, "a": [8.8, 69.775], "b": [8.8, 70.5]}, {"net": "AMP_SD", "layer": 1, "width": 0.16, "a": [8.8, 70.5], "b": [8.553364, 70.746636]}, {"net": "AMP_SD", "layer": 1, "width": 0.16, "a": [8.553364, 70.746636], "b": [8.553364, 71.2]}], "vias": []};

const exported=await eda.pcb_Net.getNetlist('JLCEDA');
const netlist=JSON.parse(Array.isArray(exported)?exported[0]:exported);
if(Object.keys(netlist.components).length!==64||netlist.components.packv03_r5_r20)throw Error('Unexpected PCB inventory');
if(netlist.components.gge1.pinInfoMap['9'].net||netlist.components.gge4.pinInfoMap['4'].net!=='VSYS')throw Error('Original amplifier nets changed');
if(!await eda.pcb_PrimitiveLine.delete(remove))throw Error('Old SD-to-VSYS branch removal failed');
netlist.components.gge1.pinInfoMap['9'].net='AMP_EN';
netlist.components.gge4.pinInfoMap['4'].net='AMP_SD';
netlist.components.packv03_r5_r20=addition;
Object.assign(netlist.components.packv03_r5_u10.props,timing);
const updated=await eda.pcb_Net.setNetlist('JLCEDA',JSON.stringify(netlist));
if(!updated)throw Error('Netlist ECO failed after branch removal; inspect before retry');
const cs=await eda.pcb_PrimitiveComponent.getAll();const r=cs.find(x=>x.getState_Designator()==='R20');
if(cs.length!==65||!r)throw Error('R20 import incomplete');
if(!await eda.pcb_PrimitiveComponent.modify(r.getState_PrimitiveId(),{x:7.8/.0254,y:71.2/.0254,rotation:0,layer:1}))throw Error('R20 placement failed');
const added=[];for(const l of plan.lines){const v=await eda.pcb_PrimitiveLine.create(l.net,l.layer,l.a[0]/.0254,l.a[1]/.0254,l.b[0]/.0254,l.b[1]/.0254,l.width/.0254,false);if(!v)throw Error('AMP_SD route failed');added.push(v);}
const rebuilt=[];for(const q of await eda.pcb_PrimitivePour.getAll())rebuilt.push(await q.rebuildCopperRegion());
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,baseline,before,remove,updated,R20:r.getState_PrimitiveId(),added,rebuilt,source:await eda.sys_FileManager.getDocumentSource(),drc:await eda.pcb_Drc.check(true,false,true)};
