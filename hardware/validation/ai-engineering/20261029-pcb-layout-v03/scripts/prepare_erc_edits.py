#!/usr/bin/env python3
import json,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
BODY=r'''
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
'''
def main():
    plans=json.loads((ROOT/'snapshots/erc-symbol-plan.json').read_text())
    for p in plans:
        if p['ref']=='C1':continue
        result=json.loads((ROOT/'snapshots'/f"erc-copy-{p['index']:02d}-{p['ref']}.json").read_text())
        assert result['type']=='result'
        p['private_uuid']=result['result']['uuid']
        (ROOT/'scripts'/f"erc-edit2-{p['index']:02d}-{p['ref']}.js").write_text('const p='+json.dumps(p,ensure_ascii=False)+';\n'+BODY)
    (ROOT/'snapshots/erc-symbol-plan.json').write_text(json.dumps(plans,ensure_ascii=False,indent=2))
    print('Prepared 24 native symbol edits')
if __name__=='__main__':main()
