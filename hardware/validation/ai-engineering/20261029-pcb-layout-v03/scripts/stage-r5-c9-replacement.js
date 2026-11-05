if(identity.uuid!=='84f6d612d3f054de')throw Error('Wrong R5 P1');
const cs=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAll()));if(cs.filter(c=>c.designator).length!==56||!cs.some(c=>c.primitiveId==='24e80a5e22b82467'))throw Error('Unexpected starting state');
const beforeSource=await eda.sys_FileManager.getDocumentSource();
const part=await eda.sch_PrimitiveComponent.create({uuid:'0a47c79baacd43f7acc3b52d574f6643',libraryUuid:'97be4eb72ce146b1b2c83b2b56b91851'},1250,1480,undefined,90,false,true,true);
if(!part)throw Error('Replacement staging failed');await eda.sch_Document.save();
return {beforeSource,staged:part,stage:'Temporary replacement overlaps C9; not accepted until separate fresh pin readback and original removal'};
