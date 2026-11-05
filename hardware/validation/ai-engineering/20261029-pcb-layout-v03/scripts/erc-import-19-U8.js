const p={"index": 19, "ref": "U8", "refs": ["U8"], "symbol": "e633c4ea5d604078", "source_uuid": "e7d510c821e64e5aa598f76deede4895", "source_library": "0819f05c4eef4c71ace90d822a990e87", "private_library": "97be4eb72ce146b1b2c83b2b56b91851", "types": {"1": "Power", "2": "IN", "3": "Ground", "4": "IN", "5": "Power", "6": "IN", "7": "IN", "8": "Power", "9": "Ground", "10": "IN", "11": "Ground"}, "expected_pins": {"e4": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 4, "display": true, "x": 60, "y": -20, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}, "e8": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 8, "display": true, "x": 60, "y": -40, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}, "e12": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 12, "display": true, "x": 60, "y": 40, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}, "e16": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 16, "display": true, "x": -60, "y": -40, "length": 20, "rotation": 0, "color": null, "pinShape": "NONE"}, "e20": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 20, "display": true, "x": -60, "y": -20, "length": 20, "rotation": 0, "color": null, "pinShape": "NONE"}, "e24": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 24, "display": true, "x": -60, "y": 10, "length": 20, "rotation": 0, "color": null, "pinShape": "NONE"}, "e28": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 28, "display": true, "x": -60, "y": 40, "length": 20, "rotation": 0, "color": null, "pinShape": "NONE"}, "e32": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 32, "display": true, "x": -60, "y": -10, "length": 20, "rotation": 0, "color": null, "pinShape": "NONE"}, "e36": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 36, "display": true, "x": 60, "y": 30, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}, "e40": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 40, "display": true, "x": 60, "y": 0, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}, "e44": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 44, "display": true, "x": 60, "y": 20, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}}, "expected_pin_attributes": {"e4": {"Pin Name": "VOUT", "Pin Number": "1", "Pin Type": "Power"}, "e8": {"Pin Name": "L2", "Pin Number": "2", "Pin Type": "Undefined"}, "e12": {"Pin Name": "PGND", "Pin Number": "3", "Pin Type": "Power"}, "e16": {"Pin Name": "L1", "Pin Number": "4", "Pin Type": "Undefined"}, "e20": {"Pin Name": "VIN", "Pin Number": "5", "Pin Type": "Power"}, "e24": {"Pin Name": "EN", "Pin Number": "6", "Pin Type": "Undefined"}, "e28": {"Pin Name": "PS/SYNC", "Pin Number": "7", "Pin Type": "Undefined"}, "e32": {"Pin Name": "VINA", "Pin Number": "8", "Pin Type": "Power"}, "e36": {"Pin Name": "GND", "Pin Number": "9", "Pin Type": "Power"}, "e40": {"Pin Name": "FB", "Pin Number": "10", "Pin Type": "Undefined"}, "e44": {"Pin Name": "PAD", "Pin Number": "11", "Pin Type": "Power"}}, "components": {"27e06979d061f6e8": "U8"}, "private_uuid": "bf8c09df36b34a47a9b2128f3b1691c4"};

const external=await eda.lib_Symbol.getDocumentSource(p.private_uuid,p.private_library);
const libRecords=external.split('\n').filter(l=>l.includes('||')).map(l=>{const [h,b]=l.split('||');return [JSON.parse(h),JSON.parse(b.replace(/\|$/,''))];});
const nums={};const types={};
for(const [h,b] of libRecords)if(h.type==='ATTR'){
 if(b.key==='Pin Number')nums[b.parentId]=b.value;
 if(b.key==='Pin Type')types[b.parentId]=b.value;
}
for(const [id,expected] of Object.entries(p.expected_pin_attributes))if(types[id]!==p.types[expected['Pin Number']])throw Error('Saved library model mismatch');
for(const [h,b] of libRecords)if(h.type==='PIN'){
 if(!p.expected_pins[h.id])throw Error('Unexpected pin');
 for(const key of ['x','y','rotation','length'])if(Math.abs(b[key]-p.expected_pins[h.id][key])>0.000001)throw Error('Saved geometry mismatch');
 if(b.partId!==p.expected_pins[h.id].partId)throw Error('Part changed');
}
await eda.dmt_EditorControl.activateDocument('f23f330afa40ba2e@fcdb968b44ed42aea16e526ed94a0932');
if((await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid!=='f23f330afa40ba2e')throw Error('Wrong R4');
const probe=await eda.sch_PrimitiveComponent.create({libraryType:'2',libraryUuid:p.private_library,uuid:p.private_uuid},2500,2500,undefined,0,false,false,false);
if(!probe)throw Error('No symbol probe');
const q=JSON.parse(JSON.stringify(probe));
try{
 const probePins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(q.primitiveId);
 if(probePins.length!==Object.keys(p.types).length)throw Error('Probe pin count differs');
 for(const pin of probePins){const v=JSON.parse(JSON.stringify(pin));if(v.pinType!==p.types[v.pinNumber])throw Error('Instantiated pin type differs');}
 const source=await eda.sys_FileManager.getDocumentSource();let count=0;
 const out=source.split('\n').map(line=>{
  if(!line.includes('||'))return line;const [head,body]=line.split('||');const h=JSON.parse(head),b=JSON.parse(body.replace(/\|$/,''));
  if(h.type==='ATTR'&&b.key==='Symbol'&&p.components[b.parentId]){
   if(![p.symbol,q.symbol.uuid].includes(b.value))throw Error('Unexpected original symbol '+p.components[b.parentId]);
   b.value=q.symbol.uuid;count++;return head+'||'+JSON.stringify(b)+'|';
  }return line;
 });
 if(count!==p.refs.length)throw Error('Replacement count differs');
 const written=await eda.sys_FileManager.setDocumentSource(out.join('\n'));if(!written)throw Error('R4 update failed');
 return {ref:p.ref,refs:p.refs,cached_uuid:q.symbol.uuid,private_uuid:p.private_uuid,count,written,probe:q.primitiveId};
}finally{
 await eda.sch_PrimitiveComponent.delete(q.primitiveId);
 if(!await eda.sch_Document.save())throw Error('R4 save failed');
}
