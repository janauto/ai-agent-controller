if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
return {mode:await eda.pcb_Layer.setInactiveLayerDisplayMode(0),transparency:await eda.pcb_Layer.setInactiveLayerTransparency(0),layers:await eda.pcb_Layer.getAllLayers()};
