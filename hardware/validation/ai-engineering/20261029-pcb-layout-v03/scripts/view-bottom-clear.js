if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
return {clear:await eda.pcb_SelectControl.clearSelected(),layer:await eda.pcb_Layer.selectLayer(2)};
