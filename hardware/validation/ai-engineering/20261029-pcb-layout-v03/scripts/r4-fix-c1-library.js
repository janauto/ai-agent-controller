await eda.dmt_EditorControl.activateDocument('f23f330afa40ba2e@fcdb968b44ed42aea16e526ed94a0932');
if((await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid!=='f23f330afa40ba2e')throw Error('Wrong R4');
const library='97be4eb72ce146b1b2c83b2b56b91851';
const symbol='b8102689d17c4fb9b4f6a960d384fba3';
const source=await eda.lib_Symbol.getDocumentSource(symbol,library);
if(!source)throw Error('Missing copied symbol');
let count=0;const pins=[];
const out=source.split('\n').map(line=>{
 if(!line.includes('||'))return line;
 const [head,body]=line.split('||');const h=JSON.parse(head),b=JSON.parse(body.replace(/\|$/,''));
 if(h.type==='PIN')pins.push([b.x,b.y,b.length,b.rotation]);
 if(h.type==='ATTR'&&b.key==='Pin Type'){b.value='Passive';count++;return head+'||'+JSON.stringify(b)+'|';}
 return line;
});
if(count!==2||JSON.stringify(pins)!==JSON.stringify([[-20,0,10,0],[20,0,10,180]]))throw Error('Geometry or pin count changed');
const updated=await eda.lib_Symbol.updateDocumentSource(symbol,library,out.join('\n'));
if(!updated)throw Error('Symbol update failed');
const associated=await eda.lib_Device.modify('39ca6ca1010e4e139d3ba8e61c9c5e3e',library,undefined,undefined,{symbol:{uuid:symbol,libraryUuid:library}});
return {updated,associated,count,pins,originalSource:source};
