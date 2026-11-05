if(identity.uuid!=='8d568d130b8828f8')throw Error('Wrong main PCB');
const sourceBefore=await eda.sys_FileManager.getDocumentSource();
const checks=await eda.pcb_Drc.check(true,false,true);if(checks.some(x=>x.name!=='Connection Error'&&x.count))throw Error('Resolve non-connectivity DRC before autorouting');
const routingNets=["MCU_EN", "USB_CC2", "USB_CC1", "BAT_NTC", "I2C_SDA", "I2C_SCL", "MIC_DOUT", "CHG_INT", "KEY_LEFT", "KEY_RIGHT", "KEY_VOICE", "KEY_DRAW", "BOOT_N", "I2S_BCLK", "I2S_WS", "SPK_DIN", "USB_VBUS_PRESENT", "IMU_INT", "USB_VBUS_SENSE"];
return {identity,routingNets,sourceBefore,result:await eda.pcb_Document.autoRouting({layers:[1,2],RoutingNets:routingNets})};
