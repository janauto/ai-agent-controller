if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong main');
const beforeBoards=await eda.dmt_Board.getAllBoardsInfo(),beforePcbs=await eda.dmt_Pcb.getAllPcbsInfo();if(beforeBoards.length!==1||beforePcbs.length!==3)throw Error('Unexpected project inventory; inspect before retry');
const trial=await eda.dmt_Pcb.copyPcb('0133d0f8cb5cbe71');if(!trial)throw Error('Main clone failed');await eda.dmt_Pcb.modifyPcbName(trial,'PACK_V03_R5_SYNC_TRIAL');
const created=[];for(const name of ['PACK_V03_KEY_L','PACK_V03_KEY_R','PACK_V03_KEY_V','PACK_V03_KEY_S']){const b=await eda.dmt_Board.createBoard();if(!b)throw Error('Create key board failed '+name);const ok=await eda.dmt_Board.modifyBoardName(b,name);if(!ok)throw Error('Rename failed '+b);created.push({name,originalName:b});}
return {restore:'34-R5-USB-key-harness-schematic-WIP.epro2',beforeBoards,beforePcbs,trial,created,boards:await eda.dmt_Board.getAllBoardsInfo(),pcbs:await eda.dmt_Pcb.getAllPcbsInfo()};
