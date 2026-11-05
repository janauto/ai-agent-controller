const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(d.uuid!=='8c7883d2e7a5118d')throw Error('wrong');
const rects=JSON.parse(JSON.stringify(await eda.sch_PrimitiveRectangle.getAll()));if(rects.length!==8||rects.some(r=>r.color!=='#49687C'))throw Error('unexpected rectangles');
await eda.sch_PrimitiveRectangle.delete(rects.map(r=>r.primitiveId));
const cols=[[0,980],[1000,980],[2000,880],[2900,1050]];for(const[y,h]of [[3110,890],[2220,1220]])for(const[x,w]of cols)await eda.sch_PrimitiveRectangle.create(x,y,w,h,0,0,'#49687C',null,2);
const texts=JSON.parse(JSON.stringify(await eda.sch_PrimitiveText.getAll()));
for(const t of texts){const m=/^0([1-8]) /.exec(t.content);if(!m)continue;const i=Number(m[1])-1;await eda.sch_PrimitiveText.delete(t.primitiveId);await eda.sch_PrimitiveText.create(cols[i%4][0]+40,i<4?3050:2160,t.content,0,'#294C63',t.fontName,26,true,false,false,6);}
return{saved:await eda.sch_Document.save(),zoom:await eda.dmt_EditorControl.zoomToRegion(-50,4000,3270,900)};
