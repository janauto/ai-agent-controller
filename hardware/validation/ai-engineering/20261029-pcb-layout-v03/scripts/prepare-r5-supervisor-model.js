const lib='97be4eb72ce146b1b2c83b2b56b91851',symbol='c9bb6f24e84d474d83a0865b7bacfa94',footprint='78a92d2371a941f0aceb701fccf8c30d';
const st=await eda.lib_Symbol.openInEditor(symbol,lib);await eda.dmt_EditorControl.activateDocument(st);
let sr,fr;
try{
 const i=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(i.uuid!==symbol||i.parentLibraryUuid!==lib)throw Error('Wrong supervisor symbol');
 const before=await eda.sch_PrimitivePin.getAll(),types={'1':'Open Collector','2':'Power','3':'IN','4':'Passive','5':'IN','6':'Power'};
 if(before.length!==6)throw Error('Supervisor pin count');
 for(const p of before){const q=JSON.parse(JSON.stringify(p));if(!types[q.pinNumber])throw Error('Unknown supervisor pin');await eda.sch_PrimitivePin.modify(p,{x:q.x,y:q.y,rotation:q.rotation,pinType:types[q.pinNumber]});}
 if(!await eda.sch_Document.save())throw Error('Supervisor symbol save');
 const after=JSON.parse(JSON.stringify(await eda.sch_PrimitivePin.getAll()));if(after.some(p=>p.pinType!==types[p.pinNumber]))throw Error('Supervisor pin type mismatch');
 sr={before,after,source:await eda.sys_FileManager.getDocumentSource()};await eda.dmt_EditorControl.closeDocument(st);
 const ft=await eda.lib_Footprint.openInEditor(footprint,lib);await eda.dmt_EditorControl.activateDocument(ft);
 const fi=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(fi.uuid!==footprint||fi.parentLibraryUuid!==lib)throw Error('Wrong supervisor footprint');
 const fs=await eda.sys_FileManager.getDocumentSource();let n=0;
 const out=fs.split('\n').map(l=>{if(!l.includes('||'))return l;const [hs,bs]=l.split('||');const h=JSON.parse(hs);if(h.type!=='PAD')return l;const b=JSON.parse(bs.replace(/\|$/,''));n++;b.centerX=(Number(b.num)<=3?1.3:-1.3)/.0254;b.centerY=({'1':-.95,'2':0,'3':.95,'4':.95,'5':0,'6':-.95}[b.num])/.0254;b.padOffsetX=0;b.padOffsetY=0;b.relativeAngle=0;b.defaultPad={padType:'RECT',width:1.1/.0254,height:.6/.0254,radius:200*.05/.6};b.topSolderExpansion=.05/.0254;b.bottomSolderExpansion=.05/.0254;return hs+'||'+JSON.stringify(b)+'|';}).join('\n');
 if(n!==6||!await eda.sys_FileManager.setDocumentSource(out))throw Error('Supervisor land pattern update');
 if(!await eda.pcb_Document.save())throw Error('Supervisor footprint save');fr={before:fs,after:await eda.sys_FileManager.getDocumentSource()};await eda.dmt_EditorControl.closeDocument(ft);
 return {symbol,footprint,symbolEdit:sr,footprintEdit:fr};
}finally{await eda.dmt_EditorControl.openDocument('502319e8b5256f52');}
