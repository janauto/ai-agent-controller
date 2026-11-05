await eda.sch_SelectControl.doSelectPrimitives('24e80a5e22b82467');
await eda.dmt_EditorControl.zoomToRegion(1100,1800,1750,1250);
const f=await eda.dmt_EditorControl.getCurrentRenderedAreaImage();const a=new Uint8Array(await f.arrayBuffer());let s='';for(let i=0;i<a.length;i+=8192)s+=String.fromCharCode(...a.subarray(i,i+8192));return {base64:btoa(s)};
