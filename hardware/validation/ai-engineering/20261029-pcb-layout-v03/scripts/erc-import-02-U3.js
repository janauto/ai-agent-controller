const p={"index": 2, "ref": "U3", "refs": ["U3"], "symbol": "f174d64ecbd8722d", "source_uuid": "888963bbb7314ab7983af5006df7f435", "source_library": "0819f05c4eef4c71ace90d822a990e87", "private_library": "97be4eb72ce146b1b2c83b2b56b91851", "types": {"1": "IN", "2": "IN", "3": "Ground", "4": "IN", "5": "Power", "6": "OUT"}, "expected_pins": {"e4": {"partId": "SPH0645LM4H-B-8.1", "groupId": "", "locked": false, "zIndex": 4, "display": true, "x": 30, "y": -20, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e8": {"partId": "SPH0645LM4H-B-8.1", "groupId": "", "locked": false, "zIndex": 8, "display": true, "x": 30, "y": -10, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e12": {"partId": "SPH0645LM4H-B-8.1", "groupId": "", "locked": false, "zIndex": 12, "display": true, "x": 30, "y": 0, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e16": {"partId": "SPH0645LM4H-B-8.1", "groupId": "", "locked": false, "zIndex": 16, "display": true, "x": 30, "y": 10, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e20": {"partId": "SPH0645LM4H-B-8.1", "groupId": "", "locked": false, "zIndex": 20, "display": true, "x": -5, "y": -60, "length": 10, "rotation": 270, "color": null, "pinShape": "NONE"}, "e24": {"partId": "SPH0645LM4H-B-8.1", "groupId": "", "locked": false, "zIndex": 24, "display": true, "x": -5, "y": 55, "length": 10, "rotation": 90, "color": null, "pinShape": "NONE"}}, "expected_pin_attributes": {"e4": {"Pin Name": "WS", "Pin Number": "1", "Pin Type": "Undefined"}, "e8": {"Pin Name": "BCLK", "Pin Number": "4", "Pin Type": "Undefined"}, "e12": {"Pin Name": "Data_Out", "Pin Number": "6", "Pin Type": "Undefined"}, "e16": {"Pin Name": "SELECT", "Pin Number": "2", "Pin Type": "Undefined"}, "e20": {"Pin Name": "VDD", "Pin Number": "5", "Pin Type": "Undefined"}, "e24": {"Pin Name": "GND", "Pin Number": "3", "Pin Type": "Undefined"}}, "components": {"cb2c282c385594f5": "U3"}, "private_uuid": "d26a42f8668541f39e11f78ff649c30a"};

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
