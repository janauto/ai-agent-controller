if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong layout');
const src=await eda.sys_FileManager.getDocumentSource();
const lines=src.split('\n');const changed=[];const out=[];
for(const l of lines){
 if(!l.includes('||')){out.push(l);continue;}
 const [hraw,braw]=l.split('||');const h=JSON.parse(hraw);
 if(h.type!=='LAYER_PHYS'){out.push(l);continue;}
 const lid=JSON.parse(h.id)[1];const b=JSON.parse(braw.replace(/\|$/,''));
 if([15,16,362,363].includes(lid)){changed.push({layer:lid,action:'remove inactive inner stack row'});continue;}
 if(lid===361){b.material='FR4 - 2 layer 1.2mm nominal; impedance pending';b.thickness=1.0996/.0254;b.permittivity=4.6;b.zIndex=1001;changed.push({layer:lid,action:'single dielectric core',thicknessMm:1.0996});}
 out.push(hraw+'||'+JSON.stringify(b)+'|');
}
if(changed.length!==5)throw Error('Unexpected physical stack: '+JSON.stringify(changed));
const result=await eda.sys_FileManager.setDocumentSource(out.join('\n'));
return {result,changed};
