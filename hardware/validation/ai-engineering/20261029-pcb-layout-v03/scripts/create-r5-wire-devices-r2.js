const lib='97be4eb72ce146b1b2c83b2b56b91851';
const symbol=await eda.lib_Symbol.copy('267dfe40dc444c3daf5252a00586e523',lib,lib,undefined,'PACK_V03_R5_WIRE_2_R2');
if(!symbol)throw Error('Cannot copy corrected wire symbol');
const created=[];
for(const [axis,fp] of [['H','ab334d68894b446cba8ee312f86bfc30'],['V','278758037beb4375b03baa844ce1b068']]) {
 const name='PACK_V03_R5_WIRE_DEVICE_R2_'+axis;
 const uuid=await eda.lib_Device.create(lib,name,[],{symbol:{uuid:symbol,libraryUuid:lib},footprint:{uuid:fp,libraryUuid:lib}},
   'Two exposed copper solder pads, pitch 3 mm, each 1.5 x 2 mm. Manual wire soldering; no purchased connector.',
   {name:'WIRE_2_P3',designator:'J?',addIntoBom:false,addIntoPcb:true,
    otherProperty:{Value:'WIRE_2_P3','Add into BOM':'no','Convert to PCB':'yes','Assembly':'Hand-solder wires; no stencil opening'}});
 if(!uuid) throw new Error('Device creation failed: '+name);
 created.push({axis,uuid,device:await eda.lib_Device.get(uuid,lib)});
}
return {libraryUuid:lib,symbol,symbolSource:await eda.lib_Symbol.getDocumentSource(symbol,lib),created};
