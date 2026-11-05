await eda.dmt_EditorControl.openDocument('0133d0f8cb5cbe71');
await eda.dmt_EditorControl.activateDocument('0133d0f8cb5cbe71@fcdb968b44ed42aea16e526ed94a0932');
return {pcbs:await eda.dmt_Pcb.getAllPcbsInfo(),document:await eda.dmt_SelectControl.getCurrentDocumentInfo()};
