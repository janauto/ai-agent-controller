const p={"index": 4, "ref": "U5", "refs": ["U5"], "symbol": "ec35b5adb98d288f", "source_uuid": "43901f9f72a549ba93c4518268ad0f76", "source_library": "0819f05c4eef4c71ace90d822a990e87", "private_library": "97be4eb72ce146b1b2c83b2b56b91851", "types": {"A1": "Open Collector", "A2": "Power", "B1": "BI", "B2": "Power", "C1": "BI", "C2": "Power", "D1": "BI", "D2": "Ground"}, "expected_pins": {"e5": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 5, "display": true, "x": -45, "y": -15, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e9": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 9, "display": true, "x": -45, "y": -5, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e13": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 13, "display": true, "x": -45, "y": 5, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e17": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 17, "display": true, "x": -45, "y": 15, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e21": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 21, "display": true, "x": 45, "y": 15, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e25": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 25, "display": true, "x": 45, "y": 5, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e29": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 29, "display": true, "x": 45, "y": -5, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}, "e33": {"partId": "BQ25180YBGR.1", "groupId": "", "locked": false, "zIndex": 33, "display": true, "x": 45, "y": -15, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}}, "expected_pin_attributes": {"e5": {"Pin Name": "SCL", "Pin Number": "B1", "Pin Type": "Undefined"}, "e9": {"Pin Name": "SDA", "Pin Number": "C1", "Pin Type": "Undefined"}, "e13": {"Pin Name": "SYS", "Pin Number": "B2", "Pin Type": "Undefined"}, "e17": {"Pin Name": "GND", "Pin Number": "D2", "Pin Type": "Undefined"}, "e21": {"Pin Name": "TS/MR", "Pin Number": "D1", "Pin Type": "Undefined"}, "e25": {"Pin Name": "IN", "Pin Number": "A2", "Pin Type": "Undefined"}, "e29": {"Pin Name": "BAT", "Pin Number": "C2", "Pin Type": "Undefined"}, "e33": {"Pin Name": "/INT", "Pin Number": "A1", "Pin Type": "Undefined"}}, "components": {"1510ae06cd178a4a": "U5"}, "private_uuid": "883541843131490fa053a1ed8c6a36e1"};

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
