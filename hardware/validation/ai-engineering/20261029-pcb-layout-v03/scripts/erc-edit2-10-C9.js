const p={"index": 10, "ref": "C9", "refs": ["C9", "C11", "C12", "C13", "C16"], "symbol": "c91b197a59b86c93", "source_uuid": "3c33c0edca96483abf65efa14b0ea45d", "source_library": "0819f05c4eef4c71ace90d822a990e87", "private_library": "97be4eb72ce146b1b2c83b2b56b91851", "types": {"1": "Passive", "2": "Passive"}, "expected_pins": {"e5": {"partId": "CL10A105KA8NNNC.1", "groupId": "", "locked": false, "zIndex": 5, "display": true, "x": -15, "y": 0, "length": 10, "rotation": 0, "color": null, "pinShape": "NONE"}, "e9": {"partId": "CL10A105KA8NNNC.1", "groupId": "", "locked": false, "zIndex": 9, "display": true, "x": 15, "y": 0, "length": 10, "rotation": 180, "color": null, "pinShape": "NONE"}}, "expected_pin_attributes": {"e5": {"Pin Name": "1", "Pin Number": "1", "Pin Type": "IN"}, "e9": {"Pin Name": "2", "Pin Number": "2", "Pin Type": "IN"}}, "components": {"24e80a5e22b82467": "C9", "395c4923db20121a": "C11", "e40a29f764403e10": "C12", "8084dfe2c7213b02": "C13", "61e17b1c14a24cb1": "C16"}, "private_uuid": "c5d7578d7ffb461ca7561b926dadac01"};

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
