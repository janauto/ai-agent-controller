const p={"index": 19, "ref": "U8", "refs": ["U8"], "symbol": "e633c4ea5d604078", "source_uuid": "e7d510c821e64e5aa598f76deede4895", "source_library": "0819f05c4eef4c71ace90d822a990e87", "private_library": "97be4eb72ce146b1b2c83b2b56b91851", "types": {"1": "Power", "2": "IN", "3": "Ground", "4": "IN", "5": "Power", "6": "IN", "7": "IN", "8": "Power", "9": "Ground", "10": "IN", "11": "Ground"}, "expected_pins": {"e4": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 4, "display": true, "x": 60, "y": -20, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}, "e8": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 8, "display": true, "x": 60, "y": -40, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}, "e12": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 12, "display": true, "x": 60, "y": 40, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}, "e16": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 16, "display": true, "x": -60, "y": -40, "length": 20, "rotation": 0, "color": null, "pinShape": "NONE"}, "e20": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 20, "display": true, "x": -60, "y": -20, "length": 20, "rotation": 0, "color": null, "pinShape": "NONE"}, "e24": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 24, "display": true, "x": -60, "y": 10, "length": 20, "rotation": 0, "color": null, "pinShape": "NONE"}, "e28": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 28, "display": true, "x": -60, "y": 40, "length": 20, "rotation": 0, "color": null, "pinShape": "NONE"}, "e32": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 32, "display": true, "x": -60, "y": -10, "length": 20, "rotation": 0, "color": null, "pinShape": "NONE"}, "e36": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 36, "display": true, "x": 60, "y": 30, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}, "e40": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 40, "display": true, "x": 60, "y": 0, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}, "e44": {"partId": "TPS63001DRCR.1", "groupId": "", "locked": false, "zIndex": 44, "display": true, "x": 60, "y": 20, "length": 20, "rotation": 180, "color": null, "pinShape": "NONE"}}, "expected_pin_attributes": {"e4": {"Pin Name": "VOUT", "Pin Number": "1", "Pin Type": "Power"}, "e8": {"Pin Name": "L2", "Pin Number": "2", "Pin Type": "Undefined"}, "e12": {"Pin Name": "PGND", "Pin Number": "3", "Pin Type": "Power"}, "e16": {"Pin Name": "L1", "Pin Number": "4", "Pin Type": "Undefined"}, "e20": {"Pin Name": "VIN", "Pin Number": "5", "Pin Type": "Power"}, "e24": {"Pin Name": "EN", "Pin Number": "6", "Pin Type": "Undefined"}, "e28": {"Pin Name": "PS/SYNC", "Pin Number": "7", "Pin Type": "Undefined"}, "e32": {"Pin Name": "VINA", "Pin Number": "8", "Pin Type": "Power"}, "e36": {"Pin Name": "GND", "Pin Number": "9", "Pin Type": "Power"}, "e40": {"Pin Name": "FB", "Pin Number": "10", "Pin Type": "Undefined"}, "e44": {"Pin Name": "PAD", "Pin Number": "11", "Pin Type": "Power"}}, "components": {"27e06979d061f6e8": "U8"}, "private_uuid": "bf8c09df36b34a47a9b2128f3b1691c4"};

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
