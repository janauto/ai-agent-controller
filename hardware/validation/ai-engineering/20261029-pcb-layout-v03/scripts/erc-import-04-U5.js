const p={"index": 4, "ref": "U5", "refs": ["U5"], "symbol": "ec35b5adb98d288f", "source_uuid": "43901f9f72a549ba93c4518268ad0f76", "source_library": "0819f05c4eef4c71ace90d822a990e87", "private_library": "97be4eb72ce146b1b2c83b2b56b91851", "types": {"A1": "Open Collector", "A2": "Power", "B1": "BI", "B2": "Power", "C1": "BI", "C2": "Power", "D1": "BI", "D2": "Ground"}, "expected_pins": {"e5": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 5, "display": true, "x": -45, "y": -15, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e9": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 9, "display": true, "x": -45, "y": -5, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e13": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 13, "display": true, "x": -45, "y": 5, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e17": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 17, "display": true, "x": -45, "y": 15, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e21": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 21, "display": true, "x": 45, "y": 15, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e25": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 25, "display": true, "x": 45, "y": 5, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e29": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 29, "display": true, "x": 45, "y": -5, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e33": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 33, "display": true, "x": 45, "y": -15, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}}, "expected_pin_attributes": {"e5": {"Pin Name": "SCL", "Pin Number": "B1", "Pin Type": "Undefined"}, "e9": {"Pin Name": "SDA", "Pin Number": "C1", "Pin Type": "Undefined"}, "e13": {"Pin Name": "SYS", "Pin Number": "B2", "Pin Type": "Undefined"}, "e17": {"Pin Name": "GND", "Pin Number": "D2", "Pin Type": "Undefined"}, "e21": {"Pin Name": "TS/MR", "Pin Number": "D1", "Pin Type": "Undefined"}, "e25": {"Pin Name": "IN", "Pin Number": "A2", "Pin Type": "Undefined"}, "e29": {"Pin Name": "BAT", "Pin Number": "C2", "Pin Type": "Undefined"}, "e33": {"Pin Name": "/INT", "Pin Number": "A1", "Pin Type": "Undefined"}}, "components": {"1510ae06cd178a4a": "U5"}, "private_uuid": "883541843131490fa053a1ed8c6a36e1"};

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
