await eda.dmt_EditorControl.activateDocument('0133d0f8cb5cbe71@fcdb968b44ed42aea16e526ed94a0932');
if((await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
await eda.pcb_Document.zoomToBoardOutline();
return {identity:await eda.dmt_SelectControl.getCurrentDocumentInfo()};
