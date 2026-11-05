if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
await eda.pcb_SelectControl.clearSelected();
await eda.pcb_SelectControl.doSelectPrimitives(['57b8cd5be63256ad','ede921087558d791','558d3af6edcdfcbb']);
return {zoom:await eda.dmt_EditorControl.zoomToSelectedPrimitives(identity.tabId)};
