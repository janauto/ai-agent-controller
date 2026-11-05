const p={"index": 15, "ref": "R7", "refs": ["R7", "R8"], "symbol": "33de27edc9caf705", "source_uuid": "ab4a1b05c63347fc877e30d15b95594f", "source_library": "0819f05c4eef4c71ace90d822a990e87", "private_library": "97be4eb72ce146b1b2c83b2b56b91851", "types": {"1": "Passive", "2": "Passive"}, "expected_pins": {"e3": {"partId": "0603WAF5101T5E.1", "groupId": "", "locked": false, "zIndex": 3, "display": true, "x": 20, "y": 0, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e7": {"partId": "0603WAF5101T5E.1", "groupId": "", "locked": false, "zIndex": 7, "display": true, "x": -20, "y": 0, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}}, "expected_pin_attributes": {"e3": {"Pin Name": "2", "Pin Number": "2", "Pin Type": "IN"}, "e7": {"Pin Name": "1", "Pin Number": "1", "Pin Type": "IN"}}, "components": {"6ffe727dbbc4f312": "R7", "83944a6df98508a1": "R8"}, "private_uuid": "4e315b0840564677a45feb3feaf8d0e0"};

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
