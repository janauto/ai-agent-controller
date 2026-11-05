const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(d.uuid!=='8c7883d2e7a5118d'||d.parentProjectUuid!=='da0f3deddf6b4ffa81a00b0b085918dd')throw Error('Wrong document');
const spec=[[100,3110,900,890],[1020,3110,980,890],[2020,3110,880,890],[2920,3110,980,890],[100,2220,900,1220],[1020,2220,980,1220],[2020,2220,880,1220],[2920,2220,980,1220]];
const existing=JSON.parse(JSON.stringify(await eda.sch_PrimitiveRectangle.getAll()));if(existing.length)throw Error('Rectangles already exist: inspect before adding');
const added=[];for(const [x,y,w,h]of spec){const r=await eda.sch_PrimitiveRectangle.create(x,y,w,h,0,0,'#49687C',null,2);if(!r)throw Error('Rectangle creation failed');added.push(r);}
return{added,saved:await eda.sch_Document.save(),zoom:await eda.dmt_EditorControl.zoomToRegion(60,3950,3250,900)};
