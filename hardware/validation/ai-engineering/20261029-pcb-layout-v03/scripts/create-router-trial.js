if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong source PCB');
if(!await eda.pcb_Document.save())throw Error('Save failed');
const uuid=await eda.dmt_Pcb.copyPcb(identity.uuid);
if(!uuid)throw Error('Copy failed');
await eda.dmt_Pcb.modifyPcbName(uuid,'ROUTER_TRIAL_2L_CONTROL_SIGNALS');
return {source:identity,trialUuid:uuid,project:identity.parentProjectUuid};
