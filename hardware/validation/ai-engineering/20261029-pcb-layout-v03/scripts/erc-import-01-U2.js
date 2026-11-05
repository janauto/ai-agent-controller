const p={"index": 1, "ref": "U2", "refs": ["U2"], "symbol": "b10980ccc83be551", "source_uuid": "0525f090985c452ca53a8ab4fedcb56e", "source_library": "0819f05c4eef4c71ace90d822a990e87", "private_library": "97be4eb72ce146b1b2c83b2b56b91851", "types": {"1": "IN", "2": "BI", "3": "BI", "4": "OUT", "5": "Power", "6": "Ground", "7": "Ground", "8": "Power", "9": "BI", "10": "IN", "11": "OUT", "12": "IN", "13": "IN", "14": "BI"}, "expected_pins": {"e5": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 5, "display": true, "x": -45, "y": -30, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e9": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 9, "display": true, "x": -45, "y": -20, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e13": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 13, "display": true, "x": -45, "y": -10, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e17": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 17, "display": true, "x": -45, "y": 0, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e21": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 21, "display": true, "x": -45, "y": 10, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e25": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 25, "display": true, "x": -45, "y": 20, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e29": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 29, "display": true, "x": -45, "y": 30, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e33": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 33, "display": true, "x": 45, "y": 30, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e37": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 37, "display": true, "x": 45, "y": 20, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e41": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 41, "display": true, "x": 45, "y": 10, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e45": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 45, "display": true, "x": 45, "y": 0, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e49": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 49, "display": true, "x": 45, "y": -10, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e53": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 53, "display": true, "x": 45, "y": -20, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e57": {"partId": "BMI270.1", "groupId": "", "locked": false, "zIndex": 57, "display": true, "x": 45, "y": -30, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}}, "expected_pin_attributes": {"e5": {"Pin Name": "SDO", "Pin Number": "1", "Pin Type": "Undefined"}, "e9": {"Pin Name": "ASDX", "Pin Number": "2", "Pin Type": "Undefined"}, "e13": {"Pin Name": "ASCX", "Pin Number": "3", "Pin Type": "Undefined"}, "e17": {"Pin Name": "INT1", "Pin Number": "4", "Pin Type": "Undefined"}, "e21": {"Pin Name": "VDDIO", "Pin Number": "5", "Pin Type": "Undefined"}, "e25": {"Pin Name": "GNDIO", "Pin Number": "6", "Pin Type": "Undefined"}, "e29": {"Pin Name": "GND", "Pin Number": "7", "Pin Type": "Undefined"}, "e33": {"Pin Name": "VDD", "Pin Number": "8", "Pin Type": "Undefined"}, "e37": {"Pin Name": "INT2", "Pin Number": "9", "Pin Type": "Undefined"}, "e41": {"Pin Name": "OCSB", "Pin Number": "10", "Pin Type": "Undefined"}, "e45": {"Pin Name": "OSDO", "Pin Number": "11", "Pin Type": "Undefined"}, "e49": {"Pin Name": "CSB", "Pin Number": "12", "Pin Type": "Undefined"}, "e53": {"Pin Name": "SCX", "Pin Number": "13", "Pin Type": "Undefined"}, "e57": {"Pin Name": "SDX", "Pin Number": "14", "Pin Type": "Undefined"}}, "components": {"a2313a5f644ac34e": "U2"}, "private_uuid": "d2bbff31326c4c11bf69fbab2ceed35a"};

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
