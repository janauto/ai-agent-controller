const p={"index": 23, "ref": "SW1", "refs": ["SW1", "SW2", "SW5", "SW6", "SW7"], "symbol": "1a21d93227ff31b2", "source_uuid": "58b43527dd704b518389fb98df48e93e", "source_library": "0819f05c4eef4c71ace90d822a990e87", "private_library": "97be4eb72ce146b1b2c83b2b56b91851", "types": {"3": "Passive", "1": "Passive", "2": "Passive", "4": "Passive"}, "expected_pins": {"e9": {"partId": "SKQGABE010.1", "groupId": "", "locked": false, "zIndex": 9, "display": true, "x": -20, "y": -10, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e13": {"partId": "SKQGABE010.1", "groupId": "", "locked": false, "zIndex": 13, "display": true, "x": 20, "y": -10, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e17": {"partId": "SKQGABE010.1", "groupId": "", "locked": false, "zIndex": 17, "display": true, "x": -20, "y": 10, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e21": {"partId": "SKQGABE010.1", "groupId": "", "locked": false, "zIndex": 21, "display": true, "x": 20, "y": 10, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}}, "expected_pin_attributes": {"e9": {"Pin Name": "1", "Pin Number": "1", "Pin Type": "Undefined"}, "e13": {"Pin Name": "2", "Pin Number": "2", "Pin Type": "Undefined"}, "e17": {"Pin Name": "3", "Pin Number": "3", "Pin Type": "Undefined"}, "e21": {"Pin Name": "4", "Pin Number": "4", "Pin Type": "Undefined"}}, "components": {"02adfc9594bbbbfb": "SW1", "42e13f8b4cfba813": "SW2", "ab914ca4c4f2c078": "SW5", "51baa295fd3e7872": "SW6", "809ede46139f2faa": "SW7"}, "private_uuid": "73bc0e0d9a8246a3b83723003202fa9d"};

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
