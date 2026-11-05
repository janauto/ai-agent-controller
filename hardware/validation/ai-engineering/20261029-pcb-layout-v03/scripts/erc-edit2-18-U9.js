const p={"index": 18, "ref": "U9", "refs": ["U9"], "symbol": "e0ba2bd120d799df", "source_uuid": "0f94f580b82e472f955382ed98bcde1a", "source_library": "0819f05c4eef4c71ace90d822a990e87", "private_library": "97be4eb72ce146b1b2c83b2b56b91851", "types": {"1": "Passive", "2": "Ground", "3": "Passive", "4": "Passive", "5": "Power", "6": "Passive"}, "expected_pins": {"e4": {"partId": "USBLC6-2SC6.1", "groupId": "", "locked": false, "zIndex": 4, "display": true, "x": -65, "y": -30, "length": 20, "rotation": 0, "color": null, "pinShape": "NONE"}, "e8": {"partId": "USBLC6-2SC6.1", "groupId": "", "locked": false, "zIndex": 8, "display": true, "x": -65, "y": 0, "length": 20, "rotation": 0, "color": null, "pinShape": "NONE"}, "e12": {"partId": "USBLC6-2SC6.1", "groupId": "", "locked": false, "zIndex": 12, "display": true, "x": -65, "y": 30, "length": 20, "rotation": 0, "color": null, "pinShape": "NONE"}, "e16": {"partId": "USBLC6-2SC6.1", "groupId": "", "locked": false, "zIndex": 16, "display": true, "x": 65, "y": 30, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}, "e20": {"partId": "USBLC6-2SC6.1", "groupId": "", "locked": false, "zIndex": 20, "display": true, "x": 65, "y": 0, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}, "e24": {"partId": "USBLC6-2SC6.1", "groupId": "", "locked": false, "zIndex": 24, "display": true, "x": 65, "y": -30, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}}, "expected_pin_attributes": {"e4": {"Pin Name": "1", "Pin Number": "1", "Pin Type": "IN"}, "e8": {"Pin Name": "2", "Pin Number": "2", "Pin Type": "IN"}, "e12": {"Pin Name": "3", "Pin Number": "3", "Pin Type": "IN"}, "e16": {"Pin Name": "4", "Pin Number": "4", "Pin Type": "IN"}, "e20": {"Pin Name": "5", "Pin Number": "5", "Pin Type": "IN"}, "e24": {"Pin Name": "6", "Pin Number": "6", "Pin Type": "IN"}}, "components": {"d30f0b0bdda9ac15": "U9"}, "private_uuid": "ecaa8a9220ec499eb27595c9b9ac7171"};

const tab=await eda.dmt_EditorControl.openLibraryDocument(p.private_library,'2',p.private_uuid);
await eda.dmt_EditorControl.activateDocument(tab);
try {
 const active=await eda.dmt_SelectControl.getCurrentDocumentInfo();
 if(active.uuid!==p.private_uuid||active.parentLibraryUuid!==p.private_library)throw Error('Wrong private symbol');
 const before=await eda.sys_FileManager.getDocumentSource();
 const records=before.split('\n').filter(l=>l.includes('||')).map(l=>{const [h,b]=l.split('||');return [JSON.parse(h),JSON.parse(b.replace(/\|$/,''))];});
 const pins=Object.fromEntries(records.filter(([h,b])=>h.type==='PIN').map(([h,b])=>[h.id,b]));
 if(JSON.stringify(Object.keys(pins).sort())!==JSON.stringify(Object.keys(p.expected_pins).sort()))throw Error('Pin IDs drifted '+p.ref);
 for(const [id,b] of Object.entries(pins))for(const key of ['x','y','length','rotation'])if(Math.abs(b[key]-p.expected_pins[id][key])>0.000001)throw Error('Pin geometry drifted '+p.ref+' '+id+' '+key);
 const numbers={};
 for(const [h,b] of records)if(h.type==='ATTR'&&b.key==='Pin Number'&&pins[b.parentId])numbers[b.parentId]=b.value;
 for(const [id,b] of Object.entries(p.expected_pin_attributes))if(numbers[id]!==b['Pin Number'])throw Error('Pin numbering drifted');
 let count=0;
 const activePins=await eda.sch_PrimitivePin.getAll();
 for(const pin of activePins){
  const q=JSON.parse(JSON.stringify(pin));const type=p.types[q.pinNumber];if(!type)throw Error('No pin model');
  await eda.sch_PrimitivePin.modify(pin,{x:q.x,y:q.y,rotation:q.rotation,pinType:type});count++;
 }
 if(count!==Object.keys(pins).length)throw Error('Pin type count mismatch');
 const written=true;
 const saved=await eda.sch_Document.save();if(!saved)throw Error('Symbol save failed');
 const after=await eda.sys_FileManager.getDocumentSource();
 const afterRecords=after.split('\n').filter(l=>l.includes('||')).map(l=>{const [h,b]=l.split('||');return [JSON.parse(h),JSON.parse(b.replace(/\|$/,''))];});
 for(const [h,b] of afterRecords)if(h.type==='PIN')for(const key of ['x','y','length','rotation'])if(Math.abs(b[key]-pins[h.id][key])>0.000001)throw Error('Geometry changed after edit: '+p.ref+' '+h.id+' '+key+' '+pins[h.id][key]+' -> '+b[key]);
 for(const [h,b] of afterRecords)if(h.type==='ATTR'&&b.key==='Pin Type'&&pins[b.parentId])if(b.value!==p.types[numbers[b.parentId]])throw Error('Pin type did not persist');
 await eda.dmt_EditorControl.closeDocument(tab);
 return {ref:p.ref,private_uuid:p.private_uuid,written,saved,count,before,after};
} finally { await eda.dmt_EditorControl.activateDocument('f23f330afa40ba2e@fcdb968b44ed42aea16e526ed94a0932'); }
